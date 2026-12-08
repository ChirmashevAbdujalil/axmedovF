"""Bot logikasi: webhook ham, long-polling (runbot) ham shu funksiyadan foydalanadi."""
import logging

from django.conf import settings

from .models import TelegramLink
from .services import TelegramError, api, bind_telegram, check_link

log = logging.getLogger(__name__)


def send(chat_id, text, buttons=None):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if buttons:
        params["reply_markup"] = {"inline_keyboard": buttons}
    try:
        api("sendMessage", **params)
    except TelegramError as exc:
        log.warning("sendMessage xato: %s", exc)


def site_button():
    url = settings.SITE_URL + "/hujjatlar/"
    if url.startswith("https://"):
        return [{"text": "🌐 Platformaga qaytish", "url": url}]
    return None


def status_message(chat_id, link):
    ok, missing = check_link(link)
    if ok:
        rows = [b for b in [site_button()] if b]
        send(
            chat_id,
            "✅ <b>Tasdiqlandi!</b>\n\nSiz barcha kanallarga a’zo bo‘lgansiz. "
            "Endi platformadagi <b>Hujjatlarni shakllantirish</b> bo‘limidan bepul foydalanishingiz mumkin.\n\n"
            "⚠️ Eslatma: kanallardan birortasidan chiqsangiz, bo‘lim vaqtincha yopiladi "
            "(ma’lumotlaringiz o‘chmaydi).",
            rows or None,
        )
    else:
        rows = [[{"text": f"➕ {c.title}", "url": c.url}] for c in missing]
        rows.append([{"text": "🔄 A’zo bo‘ldim — tekshirish", "callback_data": "check"}])
        names = "\n".join(f"• {c.title}" for c in missing)
        send(
            chat_id,
            f"❗️ Quyidagi kanallarga a’zo bo‘lishingiz kerak:\n\n{names}\n\n"
            "A’zo bo‘lgach, «Tekshirish» tugmasini bosing.",
            rows,
        )


def handle_update(update: dict):
    if "callback_query" in update:
        cq = update["callback_query"]
        tg_user = cq["from"]
        try:
            api("answerCallbackQuery", callback_query_id=cq["id"], text="Tekshirilmoqda…")
        except TelegramError:
            pass
        link = TelegramLink.objects.filter(telegram_id=tg_user["id"]).first()
        if link:
            status_message(tg_user["id"], link)
        else:
            send(tg_user["id"], "Akkaunt bog‘lanmagan. Platformadagi «Telegram orqali tasdiqlash» tugmasini bosing.")
        return

    msg = update.get("message")
    if not msg or "text" not in msg or msg.get("chat", {}).get("type") != "private":
        return
    tg_user = msg["from"]
    chat_id = msg["chat"]["id"]
    text = msg["text"].strip()

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        token = parts[1].strip() if len(parts) > 1 else ""
        if token:
            link, result = bind_telegram(token, tg_user)
            if result == "invalid":
                send(chat_id, "⛔️ Havola eskirgan yoki noto‘g‘ri. Platformaga qaytib, tugmani qaytadan bosing.")
                return
            if result == "taken":
                send(
                    chat_id,
                    f"⛔️ Bu Telegram akkaunt allaqachon platformadagi boshqa akkauntga "
                    f"(<b>{link.user.username}</b>) bog‘langan. Bitta Telegram — bitta akkaunt.",
                )
                return
            send(chat_id, f"👋 Salom, <b>{link.user.first_name or link.user.username}</b>! Akkauntingiz bog‘landi.")
            status_message(chat_id, link)
            return
        link = TelegramLink.objects.filter(telegram_id=tg_user["id"]).first()
        if link:
            status_message(chat_id, link)
        else:
            send(
                chat_id,
                "👋 Assalomu alaykum!\n\nBu bot <b>Ijtimoiy faollik indeksi</b> platformasida obunani tasdiqlash uchun.\n"
                "Platformaga kiring va «Telegram orqali tasdiqlash» tugmasini bosing.",
                [b for b in [site_button()] if b] or None,
            )
        return

    if text in {"/check", "/tekshir"}:
        link = TelegramLink.objects.filter(telegram_id=tg_user["id"]).first()
        if link:
            status_message(chat_id, link)
        return
