"""Webhookni o'rnatish: python manage.py setwebhook"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.urls import reverse

from tg.services import api


class Command(BaseCommand):
    help = "Telegram webhookni SITE_URL asosida o‘rnatadi"

    def handle(self, *args, **opts):
        path = reverse("tg:webhook", args=[settings.TELEGRAM_WEBHOOK_SECRET])
        url = settings.SITE_URL + path
        api(
            "setWebhook",
            url=url,
            secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
            allowed_updates=["message", "callback_query"],
        )
        self.stdout.write(self.style.SUCCESS(f"Webhook o‘rnatildi: {url}"))
