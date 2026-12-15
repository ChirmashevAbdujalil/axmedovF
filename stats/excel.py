"""Statistikani Excel (.xlsx) faylga eksport qilish — openpyxl."""
from __future__ import annotations

import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .services import Stats

HEAD_FILL = PatternFill("solid", fgColor="1F3A8A")
HEAD_FONT = Font(bold=True, color="FFFFFF")
WEAK_FILL = PatternFill("solid", fgColor="FEF3C7")
THIN = Side(style="thin", color="D1D5DB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _table(ws, headers, rows, widths, start_row=1):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=c, value=h)
        cell.fill, cell.font, cell.border = HEAD_FILL, HEAD_FONT, BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, row in enumerate(rows, start_row + 1):
        for c, v in enumerate(row, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=isinstance(v, str) and len(v) > 30)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[start_row].height = 32
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    last = start_row + max(len(rows), 1)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(headers))}{last}"
    return last


def _bar_chart(ws, title, cats_col, val_col, first, last, anchor, y_title):
    if last <= first:
        return
    ch = BarChart()
    ch.type = "bar"
    ch.style = 10
    ch.title = title
    ch.y_axis.title = y_title
    ch.legend = None
    ch.height = max(6, 0.75 * (last - first + 1) + 3)
    ch.width = 18
    data = Reference(ws, min_col=val_col, min_row=first - 1, max_row=last)
    cats = Reference(ws, min_col=cats_col, min_row=first, max_row=last)
    ch.add_data(data, titles_from_data=True)
    ch.set_categories(cats)
    ch.x_axis.scaling.orientation = "maxMin"  # eng kattasi tepada
    ch.series[0].graphicalProperties.solidFill = "257DE0"
    ch.series[0].graphicalProperties.line.solidFill = "257DE0"
    ws.add_chart(ch, anchor)


def build_xlsx(st: Stats) -> bytes:
    wb = Workbook()
    k = st.kpi

    # 1. Umumiy
    ws = wb.active
    ws.title = "Umumiy"
    ws["A1"] = "Ijtimoiy faollik indeksi — statistika"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = st.scope.label
    ws["A3"] = f"Yaratilgan: {timezone.localtime():%d.%m.%Y %H:%M}"
    ws["A2"].font = ws["A3"].font = Font(color="6B7280")
    _table(ws, ["Ko‘rsatkich", "Qiymat"], [
        ("Ro‘yxatdan o‘tgan talabalar", k["students"]),
        ("Telegram orqali tasdiqlangan", k["verified"]),
        ("Tasdiqlanganlar ulushi, %", k["verified_pct"]),
        ("Kamida 1 ta hujjat tayyorlaganlar (faol)", k["active"]),
        ("Faol talabalar ulushi, %", k["active_pct"]),
        ("Hali hujjat tayyorlamaganlar", k["inactive"]),
        ("Jami sahifalar (tadbirlar)", k["pages"]),
        ("Faol talabaga o‘rtacha sahifa", k["avg"]),
        ("Tyutor tasdiqlagan sahifalar", k["approved"]),
        ("Tasdiqlanganlar ulushi, %", k["approved_pct"]),
        ("Tekshirilmagan (kutilayotgan) sahifalar", k["pending"]),
        ("Rad etilgan sahifalar", k["rejected"]),
        ("Tekshirilgan sahifalar ulushi, %", k["reviewed_pct"]),
        ("Rad etilgan sahifasi bor talabalar", k["with_rejected"]),
        ("Shu hafta qo‘shilgan sahifalar", k["pages_week"]),
        ("Shu hafta ro‘yxatdan o‘tganlar", k["new_students_week"]),
    ], [46, 16], start_row=5)
    ws.auto_filter.ref = None

    # 2. Fakultetlar
    ws = wb.create_sheet("Fakultetlar")
    rows = [(f["name"], f["students"], f["active"], f["active_pct"], f["pages"], f["avg"], f["approved"])
            for f in st.faculties]
    last = _table(ws, ["Fakultet", "Talabalar", "Faol talabalar", "Faollik, %", "Sahifalar", "Faolga o‘rtacha",
                       "Tasdiqlangan"], rows, [52, 12, 14, 12, 12, 15, 13])
    _bar_chart(ws, "Fakultetlar: tayyorlangan sahifalar", 1, 5, 2, last, "H2", "Sahifalar")

    # 3. Yo'nalishlar
    ws = wb.create_sheet("Yo‘nalishlar")
    rows = [(d["name"], d["pages"], d["students"], d["coverage"], "⚠ Sust" if d["weak"] else "")
            for d in st.directions]
    last = _table(ws, ["Yo‘nalish", "Sahifalar", "Talabalar", "Faollar qamrovi, %", "Holat"],
                  rows, [52, 12, 12, 18, 12])
    for r in range(2, last + 1):
        if ws.cell(row=r, column=5).value:
            for c in range(1, 6):
                ws.cell(row=r, column=c).fill = WEAK_FILL
    _bar_chart(ws, "Yo‘nalishlar: tayyorlangan sahifalar", 1, 2, 2, last, "G2", "Sahifalar")

    # 4. Kesim x yo'nalish (fakultet / tyutor / guruh)
    label = st.matrix.get("label", "Fakultet")
    ws = wb.create_sheet(f"{label}×yo‘nalish")
    cols = st.matrix["cols"]
    headers = [label] + [d["name"] for d in cols] + ["Jami"]
    rows = [[r["segment"]["name"]] + [c["value"] for c in r["cells"]] + [r["total"]] for r in st.matrix["rows"]]
    rows.append(["Jami"] + [d["pages"] for d in cols] + [sum(d["pages"] for d in cols)])
    last = _table(ws, headers, rows, [44] + [16] * len(cols) + [10])
    ws.row_dimensions[1].height = 60
    if cols and len(rows) > 1:
        rng = f"B2:{get_column_letter(len(cols) + 1)}{last - 1}"
        ws.conditional_formatting.add(rng, ColorScaleRule(
            start_type="num", start_value=0, start_color="F1F3F7", end_type="max", end_color="1757AC"))
    for c in range(1, len(headers) + 1):
        ws.cell(row=last, column=c).font = Font(bold=True)

    # 5. Tyutorlar
    ws = wb.create_sheet("Tyutorlar")
    rows = [(t["name"], t["faculty"], t["students"], t["active"], t["active_pct"], t["pages"], t["approved"],
             t["pages"] - t["approved"], t["pending"], t["rejected"], t["reviewed_pct"]) for t in st.tutors]
    _table(ws, ["Tyutor", "Fakultet", "Talabalar", "Faol talabalar", "Faollik, %", "Sahifalar", "Tasdiqlangan",
                "Tasdiqlanmagan", "Kutilmoqda", "Rad etilgan", "Tekshirilgan, %"], rows,
           [34, 40, 12, 14, 12, 12, 13, 15, 12, 12, 14])

    # 6. Talabalar
    ws = wb.create_sheet("Talabalar")
    rows = [(i, s["full_name"], s["username"], s["phone"], s["faculty__name"] or "", s["course_label"],
             s["group"], s["tutor"], "Ha" if s["telegram__is_subscribed"] else "Yo‘q", s["n"], s["dirs"],
             s["approved"], s["pending"], s["rejected"],
             timezone.localtime(s["last"]).strftime("%d.%m.%Y %H:%M") if s["last"] else "")
            for i, s in enumerate(st.students, 1)]
    _table(ws, ["№", "F.I.Sh.", "Login", "Telefon", "Fakultet", "Bosqich", "Guruh", "Tyutor", "Telegram",
                "Sahifalar", "Yo‘nalishlar", "Tasdiqlangan", "Kutilmoqda", "Rad etilgan", "Oxirgi faollik"], rows,
           [6, 30, 16, 17, 44, 14, 12, 28, 11, 11, 13, 13, 12, 12, 17])

    # 7. Bosqichlar
    ws = wb.create_sheet("Bosqichlar")
    rows = [(c["name"], c["students"], c["active"], c["active_pct"], c["pages"], c["approved"]) for c in st.courses]
    _table(ws, ["Bosqich", "Talabalar", "Faol talabalar", "Faollik, %", "Sahifalar", "Tasdiqlangan"],
           rows, [16, 12, 14, 12, 12, 13])

    # 8. Haftalik dinamika
    ws = wb.create_sheet("Dinamika")
    series = st.timeline.get("series", [])
    if series:
        rows = []
        for i, b in enumerate(series[0]["bars"]):
            rows.append([b["label"]] + [s["bars"][i]["v"] for s in series])
        last = _table(ws, ["Hafta (dushanba)"] + [s["label"] for s in series], rows, [18] + [22] * len(series))
        _bar_chart(ws, "Haftalik qo‘shilgan sahifalar", 1, 2, 2, last, "F2", "Sahifalar")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
