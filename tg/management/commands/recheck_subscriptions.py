"""Barcha bog'langan foydalanuvchilar obunasini qayta tekshiradi (cron uchun).

    */30 * * * * python manage.py recheck_subscriptions
"""
import time

from django.core.management.base import BaseCommand

from tg.models import TelegramLink
from tg.services import check_link


class Command(BaseCommand):
    help = "Obunalarni ommaviy qayta tekshirish"

    def handle(self, *args, **opts):
        total = left = 0
        for link in TelegramLink.objects.exclude(telegram_id=None).iterator():
            was = link.is_subscribed
            ok, _ = check_link(link)
            total += 1
            if was and not ok:
                left += 1
            time.sleep(0.05)  # Telegram limitlariga hurmat
        self.stdout.write(self.style.SUCCESS(f"Tekshirildi: {total}, kanaldan chiqqanlar: {left}"))
