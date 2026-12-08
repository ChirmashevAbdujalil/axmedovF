import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .bot import handle_update
from .models import Channel, TelegramLink
from .services import (
    TelegramError,
    api,
    deep_link,
    get_link,
    set_webhook,
    subscription_state,
    webhook_enabled,
    webhook_url,
)

log = logging.getLogger(__name__)


@login_required
def gate(request):
    state = subscription_state(request.user, force=True)
    if state["allowed"]:
        nxt = request.GET.get("next", "")
        if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            nxt = "reports:index"
        return redirect(nxt)
    return render(
        request,
        "tg/gate.html",
        {
            "state": state,
            "deep_link": deep_link(state["link"]),
            "bot_username": settings.TELEGRAM_BOT_USERNAME,
            "next": request.GET.get("next", ""),
        },
    )


@login_required
def status(request):
    """Sahifa har bir necha soniyada so'raydi — bot tasdiqlaganini bilish uchun."""
    state = subscription_state(request.user, force=request.GET.get("force") == "1")
    return JsonResponse(
        {
            "allowed": state["allowed"],
            "reason": state["reason"],
            "linked": state["link"].is_linked,
            "missing": [{"title": c.title, "url": c.url} for c in state["missing"]],
        }
    )


@login_required
@require_POST
def unlink(request):
    """Telegram akkauntni almashtirish (hujjatlar saqlanib qoladi)."""
    link = get_link(request.user)
    link.telegram_id = None
    link.tg_username = ""
    link.tg_name = ""
    link.is_subscribed = False
    link.checked_at = None
    link.save()
    link.regenerate_token()
    messages.info(request, "Telegram akkaunt uzildi. Yangi akkauntni bog‘lashingiz mumkin.")
    return redirect("tg:gate")


@csrf_exempt
@require_POST
def webhook(request, secret):
    header = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if secret != settings.TELEGRAM_WEBHOOK_SECRET or header != settings.TELEGRAM_WEBHOOK_SECRET:
        return HttpResponseForbidden()
    try:
        update = json.loads(request.body.decode("utf-8"))
        handle_update(update)
    except Exception:  # Telegram qayta-qayta yubormasligi uchun doim 200
        log.exception("Webhook update xatosi")
    return JsonResponse({"ok": True})


@staff_member_required
def setup(request):
    """Admin uchun: bot, webhook va kanallar holati — terminalsiz boshqarish."""
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "set":
                set_webhook()
                messages.success(request, "Webhook o‘rnatildi. Bot endi sayt ichida ishlaydi.")
            elif action == "delete":
                api("deleteWebhook")
                messages.info(request, "Webhook o‘chirildi (polling rejimi: runbot kerak bo‘ladi).")
        except TelegramError as exc:
            messages.error(request, f"Telegram xatosi: {exc}")
        return redirect("tg:setup")

    ctx = {
        "token_set": bool(settings.TELEGRAM_BOT_TOKEN),
        "mode": settings.TELEGRAM_MODE,
        "webhook_enabled": webhook_enabled(),
        "expected_url": webhook_url(),
        "site_https": settings.SITE_URL.startswith("https://"),
        "linked": TelegramLink.objects.exclude(telegram_id=None).count(),
        "subscribed": TelegramLink.objects.filter(is_subscribed=True).count(),
    }
    try:
        me = api("getMe")
        info = api("getWebhookInfo")
        ctx.update(me=me, info=info, ok=True)
        rows = []
        for ch in Channel.objects.all():
            try:
                st = api("getChatMember", chat_id=ch.chat_id, user_id=me["id"]).get("status")
                rows.append((ch, st == "administrator", "admin" if st == "administrator" else f"admin emas ({st})"))
            except TelegramError as exc:
                rows.append((ch, False, str(exc)))
        ctx["channels"] = rows
    except TelegramError as exc:
        ctx.update(ok=False, error=str(exc))
    return render(request, "tg/setup.html", ctx)
