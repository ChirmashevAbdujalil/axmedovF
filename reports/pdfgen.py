"""PDF'ni to'g'ridan-to'g'ri (LibreOffice'siz) chizish — reportlab yordamida.

Oddiy (shared) hostinglarda LibreOffice o'rnatib bo'lmaydi. Shu sababli PDF
Word hujjatdagi joylashuvni aynan takrorlaydigan qilib sof Python'da yaratiladi:
A4, hoshiyalar, Times New Roman o'lchamidagi shrift (Liberation Serif),
jadval, rasmlar to'ri va imzolar bloki.
"""
import io
import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .docgen import CRITERION_LABEL, HEADER_FILL, _image_layout, _image_size_cm, _prepared_image

FONT_DIR = Path(__file__).resolve().parent / "static" / "reports" / "fonts"
FONT = "Serif"


def _register_fonts():
    global FONT
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    files = {
        "Serif": "LiberationSerif-Regular.ttf",
        "Serif-Bold": "LiberationSerif-Bold.ttf",
        "Serif-Italic": "LiberationSerif-Italic.ttf",
        "Serif-BoldItalic": "LiberationSerif-BoldItalic.ttf",
    }
    try:
        for name, fn in files.items():
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / fn)))
        pdfmetrics.registerFontFamily(
            "Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic", boldItalic="Serif-BoldItalic"
        )
    except Exception:  # shrift fayllari yo'q bo'lsa — standart Times
        FONT = "Times-Roman"


def _style(name, size=14, align=TA_LEFT, bold=False, italic=False, **kw):
    font = FONT
    if FONT == "Serif":
        font = {(False, False): "Serif", (True, False): "Serif-Bold",
                (False, True): "Serif-Italic", (True, True): "Serif-BoldItalic"}[(bold, italic)]
    elif bold or italic:
        font = {(True, False): "Times-Bold", (False, True): "Times-Italic", (True, True): "Times-BoldItalic"}[(bold, italic)]
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.15, alignment=align, **kw)


def _p(text, style):
    return Paragraph(escape(text or "").replace("\n", "<br/>"), style)


class _Styles:
    def __init__(self):
        _register_fonts()
        self.head_l = _style("hl", 12, TA_LEFT, bold=True, italic=True)
        self.head_r = _style("hr", 12, TA_RIGHT, bold=True, italic=True)
        self.title = _style("t", 14, TA_CENTER, bold=True)
        self.body = _style("b", 14, TA_JUSTIFY, firstLineIndent=1.25 * cm)
        self.th = _style("th", 12, TA_CENTER, bold=True)
        self.td = _style("td", 12, TA_CENTER)
        self.link = _style("l", 10, TA_LEFT, bold=True)
        self.sig_l = _style("sl", 14, TA_LEFT, bold=True)
        self.sig_r = _style("sr", 14, TA_RIGHT, bold=True)
        self.empty = _style("e", 14, TA_CENTER, italic=True)


def _entry_flowables(entry, st):
    out = []
    # Yuqori qator: mezon | yo'nalish
    head = Table([[_p(CRITERION_LABEL, st.head_l), _p(entry.direction.name, st.head_r)]], colWidths=[8.25 * cm] * 2)
    head.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    out.append(head)
    out.append(Spacer(1, 12))
    out.append(_p(entry.title, st.title))
    out.append(Spacer(1, 8))
    out.append(_p("MA’LUMOT", st.title))
    out.append(Spacer(1, 8))
    for chunk in [x.strip() for x in entry.summary.replace("\r", "").split("\n") if x.strip()]:
        out.append(_p(chunk, st.body))

    # Tadbir jadvali
    table = Table(
        [
            [_p("Tadbir nomi", st.th), _p("Tadbir o‘tkazilgan joy", st.th), _p("Tadbirni tashkil etishdagi o‘rni", st.th)],
            [_p(entry.event_name, st.td), _p(entry.event_place, st.td), _p(entry.role, st.td)],
        ],
        colWidths=[5.5 * cm] * 3,
    )
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + HEADER_FILL)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    out.append(table)

    # Link
    out.append(Spacer(1, 8))
    link = escape(entry.link or "")
    out.append(Paragraph(
        f'Link: <a href="{link}" color="#0563C1"><u>{link}</u></a>' if link else "Link:", st.link
    ))

    # Rasmlar — Word'dagi bilan bir xil o'lcham hisobi
    paths = [im.image.path for im in entry.images.all() if im.image and os.path.exists(im.image.path)]
    if paths:
        rows, max_w = _image_layout(len(paths))
        w, h = _image_size_cm(entry, rows, max_w)
        out.append(Spacer(1, 4))
        idx = 0
        for count in rows:
            count = min(count, len(paths) - idx)
            cells = []
            for _ in range(count):
                try:
                    cells.append(Image(_prepared_image(paths[idx]), width=w * cm, height=h * cm))
                except Exception:
                    cells.append("")
                idx += 1
            row = Table([cells], colWidths=[(w + 0.3) * cm] * count)
            row.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                                     ("TOPPADDING", (0, 0), (-1, -1), 0)]))
            out.append(row)

    # Imzolar — bitta blok, sahifalarga bo'linmaydi
    u = entry.user
    sig_rows = []
    pairs = [
        ("Fakultet dekani:", u.dean_signature),
        ("Fakultet yoshlar bilan ishlash bo‘yicha dekan o‘rinbosari:", u.deputy_signature),
        ("Tyutor:", u.tutor_signature),
        ("Talaba:", u.student_signature),
    ]
    for i, (label, name) in enumerate(pairs):
        sig_rows.append([_p(label, st.sig_l), _p(name, st.sig_r)])
        if i < len(pairs) - 1:
            sig_rows.append(["", ""])
    heights = [None if i % 2 == 0 else 7 for i in range(len(sig_rows))]
    sig = Table(sig_rows, colWidths=[10.5 * cm, 6 * cm], rowHeights=heights)
    sig.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    out.append(KeepTogether([Spacer(1, 10), sig]))
    return out


def build_pdf_direct(entries, title="Ijtimoiy faollik hisoboti"):
    st = _Styles()
    buf = io.BytesIO()
    doc = BaseDocTemplate(
        buf, pagesize=A4, leftMargin=3 * cm, rightMargin=1.5 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title=title, author="Faollik platformasi",
    )
    # Ichki chekinishsiz ramka — Word'dagi hoshiyalar bilan aynan bir xil matn kengligi
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="a4", frames=[frame])])
    story = []
    entries = list(entries)
    for i, e in enumerate(entries):
        if i:
            story.append(PageBreak())
        story.extend(_entry_flowables(e, st))
    if not story:
        story.append(_p("Hali hujjat qo‘shilmagan.", st.empty))
    doc.build(story)
    return buf.getvalue()


def build_pdf(entries, title="Ijtimoiy faollik hisoboti"):
    """PDF yaratish: LibreOffice bo'lsa — Word'dan aniq nusxa, bo'lmasa — to'g'ridan-to'g'ri chizish.

    settings.PDF_ENGINE: "auto" (standart), "libreoffice" yoki "reportlab".
    """
    from django.conf import settings

    from .docgen import PdfError, build_docx, docx_to_pdf, find_soffice

    engine = getattr(settings, "PDF_ENGINE", "auto")
    entries = list(entries)
    if engine == "libreoffice" or (engine == "auto" and find_soffice()):
        try:
            return docx_to_pdf(build_docx(entries, core_title=title))
        except PdfError:
            if engine == "libreoffice":
                raise
    return build_pdf_direct(entries, title=title)
