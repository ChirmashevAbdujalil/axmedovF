"""Telegram Bot API bilan ishlash va obunani tekshirish."""
import logging

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Channel, TelegramLink

log = logging.getLogger(__name__)

MEMBER_STATUSES = {"creator", "administrator", "member", "restricted"}


class TelegramError(Exception):
    pass


def api(method, **params):
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        raise TelegramError("TELEGRAM_BOT_TOKEN sozlanmagan")
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=10)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise TelegramError(str(exc)) from exc
    if not data.get("ok"):
        raise TelegramError(data.get("description", "Noma’lum xato"))
    return data["result"]


# Bot kanalni tekshira olmaydigan sozlash xatolari (bot admin emas, kanal topilmadi va h.k.).
# Bunday kanal talabani to'sib qo'ymasligi kerak: u o'tkazib yuboriladi va xato logga yoziladi.
CONFIG_ERRORS = (
    "chat not found",
    "member list is inaccessible",
    "not enough rights",
    "bot is not a member",
    "bot was kicked",
    "chat_admin_required",
    "have no rights",
    "need administrator rights",
    "channel_private",
    "peer_id_invalid",
)


class ChannelConfigError(TelegramError):
    """Kanal noto'g'ri sozlangan: bot a'zolikni tekshira olmaydi."""


def is_member(chat_id, telegram_id):
    """True/False — a'zo yoki yo'q.

    Kanal sozlamasi xato bo'lsa ChannelConfigError, aloqa yo'q bo'lsa TelegramError.
    """
    try:
        res = api("getChatMember", chat_id=chat_id, user_id=telegram_id)
    except TelegramError as exc:
        text = str(exc).lower()
        # Foydalanuvchi umuman topilmasa — a'zo emas deb hisoblaymiz
        if "user not found" in text or "participant_id_invalid" in text:
            return False
        if any(k in text for k in CONFIG_ERRORS):
            raise ChannelConfigError(str(exc)) from exc
        raise
    status = res.get("status")
    if status == "restricted":
        return bool(res.get("is_member", True))
    return status in MEMBER_STATUSES


def active_channels():
    return list(Channel.objects.filter(is_active=True))


def check_link_detailed(link: TelegramLink, save=True):
    """Barcha faol kanallar bo'yicha obunani tekshiradi va natijani bazaga yozadi.

    Qaytaradi: (is_subscribed, missing_channel_objects, error)
    error — Telegram bilan aloqa bo'lmagan holatda matn (oxirgi ma'lum holat qaytadi), aks holda None.
    Noto'g'ri sozlangan kanal (bot admin emas va h.k.) talabani to'smaydi — o'tkazib yuboriladi.
    """
    channels = active_channels()
    if not link.is_linked:
        return False, channels, None
    missing = []
    try:
        for ch in channels:
            try:
                if not is_member(ch.chat_id, link.telegram_id):
                    missing.append(ch)
            except ChannelConfigError as exc:
                log.error(
                    "Kanal «%s» (%s) ni tekshirib bo'lmadi: %s. Bot kanalda ADMIN ekanini va "
                    "chat_id to'g'riligini tekshiring (/telegram/sozlash/). Kanal vaqtincha o'tkazib yuborildi.",
                    ch.title, ch.chat_id, exc,
                )
    except TelegramError as exc:
        log.warning("Obunani tekshirib bo'lmadi (%s): %s", link.user_id, exc)
        known = {c["id"] for c in link.missing_channels}
        last = [c for c in channels if c.id in known] or ([] if link.is_subscribed else channels)
        return link.is_subscribed, last, str(exc)

    link.is_subscribed = not missing
    link.missing_channels = [{"id": c.id, "title": c.title, "url": c.url} for c in missing]
    link.checked_at = timezone.now()
    if link.is_subscribed:
        link.ever_verified = True
    if save:
        link.save(update_fields=["is_subscribed", "missing_channels", "checked_at", "ever_verified"])
    return link.is_subscribed, missing, None


def check_link(link: TelegramLink, save=True):
    """Qaytaradi: (is_subscribed, missing_channel_objects)."""
    ok, missing, _ = check_link_detailed(link, save=save)
    return ok, missing


def get_link(user):
    link, _ = TelegramLink.objects.get_or_create(user=user)
    return link


def subscription_state(user, force=False):
    """Platforma uchun asosiy funksiya: foydalanuvchi bo'limdan foydalana oladimi?"""
    link = get_link(user)
    if not link.is_linked:
        return {"link": link, "allowed": False, "reason": "not_linked", "missing": active_channels()}
    if force or link.needs_recheck():
        ok, missing = check_link(link)
    else:
        ok = link.is_subscribed
        ids = {c["id"] for c in link.missing_channels}
        missing = [c for c in active_channels() if c.id in ids]
    if ok:
        return {"link": link, "allowed": True, "reason": "ok", "missing": []}
    reason = "left" if link.ever_verified else "not_subscribed"
    return {"link": link, "allowed": False, "reason": reason, "missing": missing}


@transaction.atomic
def bind_telegram(token, tg_user):
    """/start <token> kelganda: tokenga mos platforma akkauntini Telegramga bog'laydi."""
    try:
        link = TelegramLink.objects.select_for_update().select_related("user").get(token=token)
    except TelegramLink.DoesNotExist:
        return None, "invalid"
    tg_id = tg_user["id"]
    other = TelegramLink.objects.filter(telegram_id=tg_id).exclude(pk=link.pk).first()
    if other:
        return other, "taken"
    link.telegram_id = tg_id
    link.tg_username = tg_user.get("username", "") or ""
    link.tg_name = " ".join(x for x in [tg_user.get("first_name"), tg_user.get("last_name")] if x)
    link.linked_at = link.linked_at or timezone.now()
    link.save()
    # Bir martalik token: keyingi ulanish uchun yangilaymiz
    link.regenerate_token()
    return link, "ok"


def deep_link(link: TelegramLink):
    bot = settings.TELEGRAM_BOT_USERNAME
    if not bot:
        return ""
    return f"https://t.me/{bot}?start={link.token}"


# ------------------------------------------------------------------ webhook
def webhook_url():
    from django.urls import reverse

    return settings.SITE_URL + reverse("tg:webhook", args=[settings.TELEGRAM_WEBHOOK_SECRET])


def webhook_enabled():
    """Bot sayt ichida (webhook orqali) ishlashi kerakmi?"""
    mode = settings.TELEGRAM_MODE
    if mode == "polling" or not settings.TELEGRAM_BOT_TOKEN:
        return False
    return mode == "webhook" or settings.SITE_URL.startswith("https://")


def set_webhook():
    api(
        "setWebhook",
        url=webhook_url(),
        secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
        allowed_updates=["message", "callback_query"],
        max_connections=20,
    )
    return api("getWebhookInfo")


def ensure_webhook():
    """Webhook to'g'ri manzilga o'rnatilganini tekshiradi, kerak bo'lsa o'rnatadi (idempotent)."""
    info = api("getWebhookInfo")
    if info.get("url") != webhook_url():
        info = set_webhook()
        log.info("Telegram webhook o'rnatildi: %s", info.get("url"))
    return info
