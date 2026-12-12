"""Dekan va tyutorlar uchun login-parollarni yaratish.

Parollar bazada faqat shifrlangan (hash) holda saqlanadi — ochiq ko'rinishi faqat
yaratilgan paytda Excel faylga yoziladi. Shu faylni admin egalariga tarqatadi.
Birinchi kirishda har kim o'z parolini o'rnatadi (must_change_password).
"""
from __future__ import annotations

import io
import re
import secrets
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .models import Faculty, Tutor, User

PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def gen_password(length=10):
    while True:
        pwd = "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))
        if any(c.isdigit() for c in pwd) and any(c.islower() for c in pwd) and any(c.isupper() for c in pwd):
            return pwd


def _slug(text):
    text = (text or "").lower()
    for ch in "‘’'`ʻʼ":
        text = text.replace(ch, "")
    text = text.replace("ş", "sh").replace("ç", "ch")
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def unique_username(base):
    base = (base or "user")[:28].strip(".") or "user"
    name, n = base, 1
    while User.objects.filter(username__iexact=name).exists():
        n += 1
        name = f"{base}{n}"
    return name


@dataclass
class Credential:
    role: str
    full_name: str
    faculty: str
    phone: str
    username: str
    password: str
    status: str  # "yangi" yoki "parol yangilandi"


@transaction.atomic
def ensure_tutor_account(tutor: Tutor, reset=False):
    """Tyutorga hisob yaratadi. Hisob bor bo'lsa — reset=True da parolni yangilaydi, aks holda None."""
    user = tutor.user
    if user and not reset:
        return None
    password = gen_password()
    if user:
        status = "parol yangilandi"
    else:
        status = "yangi"
        user = User(username=unique_username(f"{_slug(tutor.last_name)}.{_slug(tutor.first_name)[:1]}"))
    user.first_name, user.last_name = tutor.first_name, tutor.last_name
    user.role = User.Role.TUTOR
    user.faculty = tutor.faculty
    user.phone = tutor.phone or ""
    user.is_active = True
    user.must_change_password = True
    user.set_password(password)
    user.save()
    if tutor.user_id != user.pk:
        tutor.user = user
        tutor.save(update_fields=["user"])
    return Credential("Tyutor", str(tutor), tutor.faculty.name, tutor.phone, user.username, password, status)


@transaction.atomic
def ensure_dean_account(faculty: Faculty, reset=False):
    """Fakultet dekani (dekanat) hisobi. Fakultetga bitta asosiy dekan hisobi yaratiladi."""
    user = User.objects.filter(role=User.Role.DEAN, managed_faculty=faculty).order_by("pk").first()
    if user and not reset:
        return None
    password = gen_password()
    if user:
        status = "parol yangilandi"
    else:
        status = "yangi"
        first_word = _slug(faculty.name.split()[0]) if faculty.name.split() else "fakultet"
        user = User(username=unique_username(f"dekan.{first_word}"))
        parts = (faculty.dean_name or "").replace(".", ". ").split()
        user.last_name = parts[-1] if parts else "Dekan"
        user.first_name = " ".join(parts[:-1]) if len(parts) > 1 else ""
    user.role = User.Role.DEAN
    user.managed_faculty = faculty
    user.faculty = faculty
    user.is_active = True
    user.must_change_password = True
    user.set_password(password)
    user.save()
    return Credential("Dekan", faculty.dean_name or "—", faculty.name, "", user.username, password, status)


def credentials_xlsx(creds: list[Credential], login_url: str = "") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Login-parollar"
    ws["A1"] = "Dekan va tyutorlar uchun login-parollar"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = (f"Kirish manzili: {login_url}   ·   " if login_url else "") + \
        f"Yaratilgan: {timezone.localtime():%d.%m.%Y %H:%M}. Birinchi kirishda parolni almashtirish so‘raladi."
    ws["A2"].font = Font(color="6B7280")
    ws["A3"] = "⚠ Bu faylni maxfiy saqlang va har kimga faqat o‘z login-parolini bering."
    ws["A3"].font = Font(color="B45309", bold=True)
    headers = ["№", "Rol", "F.I.Sh.", "Fakultet", "Telefon", "Login", "Parol", "Holat"]
    fill = PatternFill("solid", fgColor="1F3A8A")
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=5, column=c, value=h)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), fill
        cell.alignment = Alignment(horizontal="center")
    for r, cr in enumerate(creds, 6):
        row = [r - 5, cr.role, cr.full_name, cr.faculty, cr.phone, cr.username, cr.password, cr.status]
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
        ws.cell(row=r, column=6).font = Font(bold=True)
        ws.cell(row=r, column=7).font = Font(bold=True, name="Consolas")
    for col, w in zip("ABCDEFGH", [5, 10, 34, 46, 16, 22, 16, 18]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A6"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
