"""Sayt (WSGI) ishga tushganda bir marta bajariladigan ishlar.

1. AUTO_MIGRATE=True bo'lsa — migratsiyalar, boshlang'ich ma'lumotlar va admin akkaunt
   (terminal/SSH bo'lmagan hostinglar uchun).
2. Bot webhook rejimida bo'lsa — Telegram webhookini avtomatik o'rnatish.
   Shunda bot alohida jarayon talab qilmaydi: u saytning o'zida ishlaydi.
"""
import logging
import threading

from django.conf import settings

log = logging.getLogger(__name__)


def _auto_setup():
    from django.contrib.auth import get_user_model
    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
    from accounts.models import Faculty

    if not Faculty.objects.exists():
        call_command("load_initial", verbosity=0)
    User = get_user_model()
    if settings.ADMIN_USERNAME and settings.ADMIN_PASSWORD and not User.objects.filter(is_superuser=True).exists():
        User.objects.create_superuser(settings.ADMIN_USERNAME, "", settings.ADMIN_PASSWORD)
        log.info("Admin akkaunt yaratildi: %s", settings.ADMIN_USERNAME)


def _webhook():
    from tg.services import TelegramError, ensure_webhook, webhook_enabled

    if not webhook_enabled():
        return
    try:
        ensure_webhook()
    except TelegramError as exc:
        log.warning("Webhookni o'rnatib bo'lmadi: %s", exc)


def run():
    if settings.AUTO_MIGRATE:
        try:
            _auto_setup()
        except Exception:
            log.exception("Avtomatik sozlashda xato")
    # Tarmoq so'rovi sayt ishga tushishini sekinlashtirmasin
    threading.Thread(target=_webhook, daemon=True).start()
