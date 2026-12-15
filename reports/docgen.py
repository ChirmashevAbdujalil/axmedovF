"""Word (.docx) va PDF hujjatlarni namunaviy shablon asosida yaratish.

Har bir Entry (tadbir) — alohida sahifa. Bir yo'nalishdagi barcha tadbirlar
bitta umumiy hujjatga ketma-ket (yangi sahifadan) qo'shiladi.
"""
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageOps

FONT = "Times New Roman"
CRITERION_LABEL = "Ijtimoiy faollik indeksini baholash mezoni"
HEADER_FILL = "B4C6E7"  # namunadagi jadval sarlavhasi rangi
CONTENT_WIDTH_CM = 16.5  # A4: 21 - 3 (chap) - 1.5 (o'ng)


# ---------------------------------------------------------------- yordamchilar
_TBLPR_ORDER = [
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
    "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook",
]


def _tblpr_put(tbl_pr, el):
    """tblPr ichiga elementni OOXML sxemasi talab qilgan tartibda qo'yadi (Word talabchan)."""
    name = el.tag.split("}")[1]
    old = tbl_pr.find(qn(f"w:{name}"))
    if old is not None:
        tbl_pr.remove(old)
    rank = _TBLPR_ORDER.index(name)
    for i, child in enumerate(tbl_pr):
        cname = child.tag.split("}")[1]
        if cname in _TBLPR_ORDER and _TBLPR_ORDER.index(cname) > rank:
            tbl_pr.insert(i, el)
            return
    tbl_pr.append(el)


def _set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _set_table_borders(table, val="none"):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), "4" if val != "none" else "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    _tblpr_put(tbl_pr, borders)


def _set_cell_margins(table, left_right_cm=0.1):
    mar = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(int(left_right_cm * 567)))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _tblpr_put(table._tbl.tblPr, mar)


def _set_col_widths(table, widths_cm):
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tbl_w.set(qn("w:type"), "dxa")
    for col, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths_cm):
        col.set(qn("w:w"), str(int(w * 567)))
    for row in table.rows:
        for idx, w in enumerate(widths_cm):
            row.cells[idx].width = Cm(w)


def _run(paragraph, text, size=14, bold=False, italic=False, color=None):
    r = paragraph.add_run(text)
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    r.font.size = Pt(size)
    r.bold = bold
    r.italic = italic
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return r


def _para(container, align=None, before=0, after=0, indent_first=None):
    p = container.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    if align is not None:
        p.alignment = align
    if indent_first is not None:
        pf.first_line_indent = Cm(indent_first)
    return p


def _cell_para(cell, align=WD_ALIGN_PARAGRAPH.CENTER):
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    return p


def _add_hyperlink(paragraph, url, size=10):
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), FONT)
    rpr.append(fonts)
    for tag, val in (("w:b", None), ("w:color", "0563C1"), ("w:u", "single"), ("w:sz", str(size * 2))):
        el = OxmlElement(tag)
        if val:
            el.set(qn("w:val"), val)
        rpr.append(el)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = url
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def _prepared_image(path, ratio=(3, 2), width_px=900):
    """Rasmni bir xil nisbatga (namunadagidek 3:2) qirqib, siqib, xotirada qaytaradi.

    Shunda hujjatdagi barcha rasmlar bir tekis va chiroyli turadi,
    hujjat hajmi esa kichik bo'ladi.
    """
    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("RGB")
    height_px = int(width_px * ratio[1] / ratio[0])
    img = ImageOps.fit(img, (width_px, height_px), Image.LANCZOS, centering=(0.5, 0.45))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82, optimize=True)
    buf.seek(0)
    return buf


def _image_layout(n):
    """Rasmlar soniga qarab qatorlar va rasm kengligi (sm).

    O'lchamlar sahifaga (matn + jadval + imzolar bilan) sig'adigan qilib tanlangan.
    """
    return {
        1: ([1], 8.0),
        2: ([2], 6.6),
        3: ([3], 5.0),
        4: ([2, 2], 5.0),
        5: ([3, 2], 5.0),
        6: ([3, 3], 5.0),
    }.get(n, ([3] * ((n + 2) // 3), 5.0))


# ------------------------------------------------------------------ bo'limlar
def _header(doc, direction_name):
    t = doc.add_table(rows=1, cols=2)
    _set_table_borders(t, "none")
    _set_col_widths(t, [8.25, 8.25])
    left, right = t.rows[0].cells
    _run(_cell_para(left, WD_ALIGN_PARAGRAPH.LEFT), CRITERION_LABEL, size=12, bold=True, italic=True)
    _run(_cell_para(right, WD_ALIGN_PARAGRAPH.RIGHT), direction_name, size=12, bold=True, italic=True)


def _title(doc, title):
    for i, line in enumerate([x.strip() for x in title.splitlines() if x.strip()] or [title]):
        _run(_para(doc, WD_ALIGN_PARAGRAPH.CENTER, before=12 if i == 0 else 0), line, bold=True)
    _run(_para(doc, WD_ALIGN_PARAGRAPH.CENTER, before=8, after=8), "MA’LUMOT", bold=True)


def _summary(doc, text):
    paragraphs = [x.strip() for x in text.replace("\r", "").split("\n") if x.strip()]
    for chunk in paragraphs:
        _run(_para(doc, WD_ALIGN_PARAGRAPH.JUSTIFY, indent_first=1.25), chunk)


def _event_table(doc, entry):
    t = doc.add_table(rows=2, cols=3)
    t.style = doc.styles["Table Grid"]
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_col_widths(t, [5.5, 5.5, 5.5])
    heads = ["Tadbir nomi", "Tadbir o‘tkazilgan joy", "Tadbirni tashkil etishdagi o‘rni"]
    values = [entry.event_name, entry.event_place, entry.role]
    for i, (h, v) in enumerate(zip(heads, values)):
        hc, vc = t.rows[0].cells[i], t.rows[1].cells[i]
        _set_cell_shading(hc, HEADER_FILL)
        hc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        vc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        _run(_cell_para(hc), h, size=12, bold=True)
        _run(_cell_para(vc), v, size=12)


def _link(doc, url):
    p = _para(doc, before=8)
    _run(p, "Link: ", size=10, bold=True)
    if url:
        _add_hyperlink(p, url, size=10)


# ---- sahifa joyini taxminiy hisoblash (rasmlarni bir sahifaga sig'dirish uchun)
PAGE_BODY_CM = 25.7  # 29.7 - 2 - 2
LINE14, LINE12, LINE10 = 0.57, 0.49, 0.42  # sm: bitta qator balandligi


def _lines(text, chars_per_line):
    return sum(max(1, -(-len(chunk) // chars_per_line)) for chunk in text.split("\n") if chunk.strip()) or 1


def _estimate_used_cm(entry):
    """Rasmlardan tashqari hamma narsa egallaydigan taxminiy balandlik (sm)."""
    used = LINE12  # yuqori sarlavha (mezon | yo'nalish)
    used += 0.42 + LINE14 * _lines(entry.title, 70) + 0.56 + LINE14  # sarlavha + MA'LUMOT
    used += LINE14 * _lines(entry.summary, 80)
    cell_lines = max(_lines(v, 24) for v in (entry.event_name, entry.event_place, entry.role))
    used += LINE12 * 2 + LINE12 * cell_lines + 0.3  # jadval
    used += 0.28 + LINE10  # Link
    used += 0.42 + LINE14 * 6 + 0.25 * 3  # imzolar bloki
    return used


def _image_size_cm(entry, rows, max_width):
    """Sahifada qolgan joyga qarab rasm o'lchamini tanlaydi (3:2 nisbat)."""
    free = PAGE_BODY_CM - 0.6 - _estimate_used_cm(entry) - 0.3  # 0.6 — zaxira
    per_row = free / len(rows) - 0.25
    height = min(max_width * 2 / 3, per_row)
    height = max(height, MIN_IMAGE_HEIGHT)  # juda mayda bo'lib ketmasin
    return height * 1.5, height


MIN_IMAGE_HEIGHT = 2.3


def fits_one_page(entry, image_count):
    """Talabaga ogohlantirish uchun: hujjat bir sahifaga sig'adimi?"""
    if not image_count:
        return _estimate_used_cm(entry) <= PAGE_BODY_CM - 0.6
    rows, _ = _image_layout(image_count)
    free = PAGE_BODY_CM - 0.6 - _estimate_used_cm(entry) - 0.3
    return free / len(rows) - 0.25 >= MIN_IMAGE_HEIGHT


def _images(doc, entry, images):
    paths = [im.image.path for im in images if im.image and os.path.exists(im.image.path)]
    if not paths:
        return
    rows, max_width = _image_layout(len(paths))
    width, height = _image_size_cm(entry, rows, max_width)
    gap = 0.3  # rasmlar orasidagi masofa (sm) = ikki tomondagi katak chetlari
    _para(doc, after=4).paragraph_format.line_spacing = Pt(4)
    idx = 0
    for count in rows:
        count = min(count, len(paths) - idx)
        # Har bir qator — chegarasiz, markazlashgan jadval: rasmlar aniq joylashadi
        t = doc.add_table(rows=1, cols=count)
        _set_table_borders(t, "none")
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_cell_margins(t, gap / 2)
        _set_col_widths(t, [width + gap] * count)
        for j in range(count):
            p = _cell_para(t.rows[0].cells[j])
            p.paragraph_format.space_after = Pt(3)
            try:
                p.add_run().add_picture(_prepared_image(paths[idx]), width=Cm(width), height=Cm(height))
            except Exception:  # buzilgan rasm butun hujjatni buzmasin
                pass
            idx += 1


def _signatures(doc, user):
    rows = [
        ("Fakultet dekani:", user.dean_signature),
        ("Fakultet yoshlar bilan ishlash bo‘yicha dekan o‘rinbosari:", user.deputy_signature),
        ("Tyutor:", user.tutor_signature),
        ("Talaba:", user.student_signature),
    ]
    _para(doc, after=6).paragraph_format.line_spacing = Pt(6)
    t = doc.add_table(rows=len(rows) * 2 - 1, cols=2)
    _set_table_borders(t, "none")
    _set_col_widths(t, [10.5, 6.0])
    for i, (label, name) in enumerate(rows):
        r = t.rows[i * 2]
        _run(_cell_para(r.cells[0], WD_ALIGN_PARAGRAPH.LEFT), label, bold=True)
        nc = r.cells[1]
        nc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        _run(_cell_para(nc, WD_ALIGN_PARAGRAPH.RIGHT), name, bold=True)
        if i < len(rows) - 1:  # namunadagidek oraliq qator
            for cell in t.rows[i * 2 + 1].cells:
                sp = _cell_para(cell)
                sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                sp.paragraph_format.line_spacing = Pt(7)
    # Imzolar bloki ikki sahifaga bo'linib ketmasin
    for row in t.rows:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))



def _footer(section, entry, first):
    """Sahifa pastidagi tasdiq belgisi. Har bir tadbir — alohida bo'lim (section), o'z pastki qismi bilan."""
    from .marks import entry_mark, qr_png

    footer = section.footer
    if not first:
        footer.is_linked_to_previous = False  # oldingi sahifaning belgisi ko'chib o'tmasin
    p0 = footer.paragraphs[0]
    p0.paragraph_format.space_after = Pt(0)
    mark = entry_mark(entry)
    if mark is None:
        return
    if not mark.approved:
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = _run(p0, "TASDIQLANMAGAN", size=11, bold=True, color="C00000")
        spacing = OxmlElement("w:spacing")
        spacing.set(qn("w:val"), "40")
        r._element.get_or_add_rPr().append(spacing)
        _run(p0, "  ·  bu sahifa tyutor tomonidan tasdiqlanmagan", size=8, color="7F7F7F")
        return
    t = footer.add_table(rows=1, cols=2, width=Cm(CONTENT_WIDTH_CM))
    _set_table_borders(t, "none")
    borders = t._tbl.tblPr.find(qn("w:tblBorders"))
    top = borders.find(qn("w:top"))
    top.set(qn("w:val"), "single")
    top.set(qn("w:sz"), "4")
    top.set(qn("w:color"), "A6A6A6")
    _set_cell_margins(t, 0)
    _set_col_widths(t, [CONTENT_WIDTH_CM - 1.6, 1.6])
    left, right = t.rows[0].cells
    left.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = _cell_para(left, WD_ALIGN_PARAGRAPH.LEFT)
    _run(p, "TASDIQLANGAN", size=9, bold=True, color="2E7D32")
    _run(p, "   ·   Tekshirish kodi: ", size=9)
    _run(p, mark.code, size=11, bold=True)
    p = _para(left, WD_ALIGN_PARAGRAPH.LEFT)
    _run(p, f"Tasdiqladi: tyutor {mark.reviewer}" + (f", {mark.date}" if mark.date else ""), size=8, color="595959")
    p = _para(left, WD_ALIGN_PARAGRAPH.LEFT)
    _run(p, f"Haqiqiyligini tekshirish: {mark.base} — kodni kiriting yoki QR kodni skanerlang", size=8, color="595959")
    png = qr_png(mark.url)
    rp = _cell_para(right, WD_ALIGN_PARAGRAPH.RIGHT)
    if png:
        rp.add_run().add_picture(io.BytesIO(png), width=Cm(1.3), height=Cm(1.3))
    # Jadvaldan keyingi bo'sh paragrafni ixchamlash
    p0.paragraph_format.line_spacing = Pt(1)
    footer._element.remove(p0._p)
    footer._element.append(p0._p)


def _new_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
    sec.left_margin, sec.right_margin = Cm(3), Cm(1.5)
    sec.footer_distance = Cm(0.5)
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    return doc


def add_entry(doc, entry, first=False):
    # Har bir tadbir — yangi sahifadan boshlanadigan alohida bo'lim (pastki belgisi o'ziniki)
    section = doc.sections[0] if first else doc.add_section(WD_SECTION.NEW_PAGE)
    _footer(section, entry, first)
    _header(doc, entry.direction.name)
    _title(doc, entry.title)
    _summary(doc, entry.summary)
    _event_table(doc, entry)
    _link(doc, entry.link)
    _images(doc, entry, list(entry.images.all()))
    _signatures(doc, entry.user)


def build_docx(entries, core_title="Ijtimoiy faollik hisoboti"):
    """Entry'lar ro'yxatidan .docx baytlarini qaytaradi."""
    doc = _new_document()
    doc.core_properties.title = core_title
    doc.core_properties.author = "IjtimoiyFaollik platformasi"
    entries = list(entries)
    if not entries:
        _run(_para(doc, WD_ALIGN_PARAGRAPH.CENTER), "Hali hujjat qo‘shilmagan.", italic=True)
    for i, e in enumerate(entries):
        add_entry(doc, e, first=(i == 0))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class PdfError(Exception):
    pass


def find_soffice():
    """LibreOffice buyrug'ini topadi (Linux/macOS: PATH; Windows: standart o'rnatish joylari)."""
    for name in (settings.SOFFICE_BIN, "soffice", "libreoffice"):
        found = shutil.which(name) if name else None
        if found:
            return found
    candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ]
    if settings.SOFFICE_BIN:
        candidates.insert(0, settings.SOFFICE_BIN)
    return next((c for c in candidates if os.path.isfile(c)), None)


def docx_to_pdf(docx_bytes):
    """LibreOffice yordamida .docx -> .pdf (formatlash Word'dagidek saqlanadi)."""
    soffice = find_soffice()
    if not soffice:
        raise PdfError("Serverda LibreOffice o‘rnatilmagan")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "hujjat.docx")
        with open(src, "wb") as f:
            f.write(docx_bytes)
        # Har so'rovga alohida profil — parallel so'rovlar to'qnashmasligi uchun (Windows'da ham to'g'ri URI)
        profile = Path(tmp, "lo-profile").as_uri()
        cmd = [soffice, f"-env:UserInstallation={profile}", "--headless", "--convert-to", "pdf", "--outdir", tmp, src]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        except (subprocess.SubprocessError, OSError) as exc:
            raise PdfError(f"PDF yaratib bo‘lmadi: {exc}") from exc
        out = os.path.join(tmp, "hujjat.pdf")
        if not os.path.exists(out):
            raise PdfError("PDF fayl yaratilmadi")
        with open(out, "rb") as f:
            return f.read()
