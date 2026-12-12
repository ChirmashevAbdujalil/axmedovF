"""Hujjat sahifasi pastidagi tasdiq belgisi: tekshirish kodi + QR yoki "TASDIQLANMAGAN".

Belgi faqat admin belgilagan tasdiqlash boshlanish vaqtidan keyin chiqadi —
undan oldin talabalarga tasdiqlash jarayoni haqida hech narsa ko'rinmaydi.
"""
from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from django.conf import settings
from django.urls import reverse
from django.utils import timezone


def verify_base():
    """Ochiq tekshirish sahifasining to'liq manzili: https://sayt/tekshirish/"""
    return settings.SITE_URL.rstrip("/") + reverse("review:verify")


def verify_link(code):
    return settings.SITE_URL.rstrip("/") + reverse("review:verify_code", args=[code])


def qr_png(data: str, box_size=8) -> bytes | None:
    try:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_M
    except ImportError:  # kutubxona o'rnatilmagan bo'lsa — QR'siz, faqat kod bilan
        return None
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=box_size, border=1)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def qr_data_uri(data: str) -> str:
    png = qr_png(data, box_size=6)
    return "data:image/png;base64," + base64.b64encode(png).decode() if png else ""


@dataclass
class Mark:
    approved: bool
    code: str = ""
    reviewer: str = ""
    date: str = ""
    url: str = ""  # QR ichidagi havola
    base: str = ""  # hujjatda yoziladigan tekshirish manzili


def entry_mark(entry) -> Mark | None:
    """None — belgi chiqmaydi (tasdiqlash hali boshlanmagan)."""
    if not entry.year.review_visible:
        return None
    if entry.is_approved and entry.verify_code:
        reviewer = ""
        if entry.reviewed_by_id:
            r = entry.reviewed_by
            reviewer = f"{(r.first_name or '')[:1]}.{r.last_name}" if r.first_name else (r.last_name or r.username)
        date = timezone.localtime(entry.reviewed_at).strftime("%d.%m.%Y") if entry.reviewed_at else ""
        return Mark(True, entry.verify_code, reviewer, date, verify_link(entry.verify_code), verify_base())
    return Mark(False)
