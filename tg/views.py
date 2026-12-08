import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .bot import handle_update
from .services import deep_link, get_link, subscription_state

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
