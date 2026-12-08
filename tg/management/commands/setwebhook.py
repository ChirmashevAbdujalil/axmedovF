"""Webhookni o'rnatish yoki o'chirish.

    python manage.py setwebhook           # o'rnatish (SITE_URL https bo'lishi kerak)
    python manage.py setwebhook --info    # holatni ko'rish
    python manage.py setwebhook --delete  # o'chirish (polling rejimiga qaytish)
"""
from django.core.management.base import BaseCommand

from tg.services import api, set_webhook, webhook_url


class Command(BaseCommand):
    help = "Telegram webhookni boshqarish"

    def add_arguments(self, parser):
        parser.add_argument("--info", action="store_true")
        parser.add_argument("--delete", action="store_true")

    def handle(self, *args, info=False, delete=False, **opts):
        if delete:
            api("deleteWebhook")
            self.stdout.write(self.style.SUCCESS("Webhook o‘chirildi"))
            return
        data = api("getWebhookInfo") if info else set_webhook()
        if not info:
            self.stdout.write(self.style.SUCCESS(f"Webhook o‘rnatildi: {webhook_url()}"))
        for k in ("url", "pending_update_count", "last_error_date", "last_error_message"):
            if k in data:
                self.stdout.write(f"  {k}: {data[k]}")
