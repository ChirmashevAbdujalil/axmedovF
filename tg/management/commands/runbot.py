"""Botni long-polling rejimida ishga tushirish (webhooksiz, oddiy serverlar uchun).

    python manage.py runbot
"""
import time

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tg.bot import handle_update
from tg.services import api, webhook_enabled


class Command(BaseCommand):
    help = "Telegram botni long-polling rejimida ishga tushiradi"

    def handle(self, *args, **opts):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN sozlanmagan (.env)")
        if webhook_enabled():
            raise CommandError(
                "Bot webhook rejimida — u saytning o‘zida ishlaydi, runbot kerak emas. "
                "Majburan polling uchun .env da TELEGRAM_MODE=polling qiling."
            )
        api("deleteWebhook", drop_pending_updates=False)
        me = api("getMe")
        self.stdout.write(self.style.SUCCESS(f"Bot ishga tushdi: @{me['username']}"))
        offset = None
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/getUpdates"
        while True:
            try:
                params = {"timeout": 50, "allowed_updates": ["message", "callback_query"]}
                if offset:
                    params["offset"] = offset
                r = requests.post(url, json=params, timeout=60).json()
                for upd in r.get("result", []):
                    offset = upd["update_id"] + 1
                    try:
                        handle_update(upd)
                    except Exception as exc:  # bitta xato butun botni to'xtatmasin
                        self.stderr.write(f"Update xatosi: {exc}")
            except requests.RequestException as exc:
                self.stderr.write(f"Tarmoq xatosi: {exc}; 5 soniyadan so‘ng qayta urinish")
                time.sleep(5)
