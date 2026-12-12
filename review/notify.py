"""Talabaga tyutor qarori haqida Telegram bot orqali xabar."""
import logging

from django.conf import settings
from django.db import transaction

from tg import services as tg_services
from tg.models import TelegramLink

log = logging.getLogger(__name__)


def notify(user, text):
    link = TelegramLink.objects.filter(user=user, telegram_id__isnull=False).first()
    if not link or not settings.TELEGRAM_BOT_TOKEN:
        return

    def send():
        try:
            tg_services.api("sendMessage", chat_id=link.telegram_id, text=text, disable_web_page_preview=True)
        except Exception as exc:  # xabar ketmasa ham qaror saqlanib qoladi
            log.warning("Tekshiruv xabari yuborilmadi: %s", exc)

    transaction.on_commit(send)


def decision_text(entry):
    site = settings.SITE_URL.rstrip("/")
    head = f"«{entry.title}»\nYo‘nalish: {entry.direction.name}"
    if entry.is_approved:
        return (f"✅ Sahifangiz tasdiqlandi!\n\n{head}\nTekshirish kodi: {entry.verify_code}\n\n"
                f"Umumiy hujjatni qayta yuklab oling — sahifa pastida tasdiq kodi va QR chiqadi.\n{site}/hujjatlar/")
    return (f"❌ Sahifangiz rad etildi\n\n{head}\nTyutor izohi: {entry.review_comment}\n\n"
            f"Sahifani tuzatib saqlasangiz, u qayta tekshiruvga yuboriladi.\n{site}/hujjatlar/")
