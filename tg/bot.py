"""Bot logikasi: webhook ham, long-polling (runbot) ham shu funksiyadan foydalanadi."""
import logging
from html import escape

from django.conf import settings

from .models import TelegramLink
from .services import TelegramError, active_channels, api, bind_telegram, check_link_detailed

log = logging.getLogger(__name__)


def send(chat_id, text, buttons=None, message_id=None):
    """Xabar yuboradi. message_id berilsa — o'sha xabarni tahrirlaydi (chat to'lib ketmasligi uchun)."""
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if buttons:
        params["reply_markup"] = {"inline_keyboard": buttons}
    if message_id:
        try:
            api("editMessageText", message_id=message_id, **params)
            return
        except TelegramError as exc:
            if "not modified" in str(exc).lower():
                return
            log.info("editMessageText bo'lmadi, yangi xabar yuboriladi: %s", exc)
    try:
        api("sendMessage", **params)
    except TelegramError as exc:
        log.warning("sendMessage xato: %s", exc)


def site_button():
    url = settings.SITE_URL + "/hujjatlar/"
    if url.startswith("https://"):
        return [{"text": "🌐 Platformaga qaytish", "url": url}]
    return None


CHECK_BUTTON = [{"text": "🔄 A’zo bo‘ldim — tekshirish", "callback_data": "check"}]


def status_message(chat_id, link, message_id=None):
    """Obunani tekshiradi, natijani yuboradi va (ok, missing, error) qaytaradi."""
    ok, missing, error = check_link_detailed(link)
    if ok:
        rows = [b for b in [site_button()] if b]
        send(
            chat_id,
            "✅ <b>Tasdiqlandi!</b>\n\nSiz barcha kanallarga a’zo bo‘lgansiz. "
            "Endi platformadagi <b>Hujjatlarni shakllantirish</b> bo‘limidan bepul foydalanishingiz mumkin.\n\n"
            "⚠️ Eslatma: kanallardan birortasidan chiqsangiz, bo‘lim vaqtincha yopiladi "
            "(ma’lumotlaringiz o‘chmaydi).",
            rows or None,
            message_id,
        )
    elif error:
        send(
            chat_id,
            "⏳ Hozir Telegram bilan aloqa bo‘lmadi, obunani tekshirib bo‘lmadi.\n\n"
            "Bir daqiqadan so‘ng «Tekshirish» tugmasini qayta bosing.",
            [CHECK_BUTTON],
            message_id,
        )
    else:
        missing = missing or active_channels()
        rows = [[{"text": f"➕ {c.title}", "url": c.url}] for c in missing]
        rows.append(CHECK_BUTTON)
        names = "\n".join(f"• <b>{escape(c.title)}</b>" for c in missing)
        send(
            chat_id,
            f"❗️ Quyidagi kanallarga a’zo bo‘lishingiz kerak:\n\n{names}\n\n"
            "A’zo bo‘lgach, «Tekshirish» tugmasini bosing.",
            rows,
            message_id,
        )
    return ok, missing, error


def handle_update(update: dict):
    if "callback_query" in update:
        cq = update["callback_query"]
        tg_user = cq["from"]
        message_id = (cq.get("message") or {}).get("message_id")
        link = TelegramLink.objects.filter(telegram_id=tg_user["id"]).first()
        if link:
            ok, _, error = status_message(tg_user["id"], link, message_id)
            note = "✅ Tasdiqlandi!" if ok else ("⏳ Aloqa yo‘q, birozdan so‘ng qayta bosing" if error else "❗️ Hali barcha kanallarga a’zo emassiz")
        else:
            note = None
            send(tg_user["id"], "Akkaunt bog‘lanmagan. Platformadagi «Telegram orqali tasdiqlash» tugmasini bosing.")
        try:
            api("answerCallbackQuery", callback_query_id=cq["id"], text=note or "")
        except TelegramError:
            pass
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
