from django.contrib import admin, messages

from .models import Channel, TelegramLink
from .services import TelegramError, api, check_link


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("title", "chat_id", "url", "is_active", "order")
    list_editable = ("is_active", "order")
    actions = ["verify_bot_admin"]

    @admin.action(description="Bot kanalda admin ekanini tekshirish")
    def verify_bot_admin(self, request, queryset):
        try:
            me = api("getMe")
        except TelegramError as exc:
            self.message_user(request, f"Bot bilan aloqa yo‘q: {exc}", messages.ERROR)
            return
        for ch in queryset:
            try:
                res = api("getChatMember", chat_id=ch.chat_id, user_id=me["id"])
                ok = res.get("status") == "administrator"
                self.message_user(
                    request,
                    f"{ch.title}: {'✅ bot admin' if ok else '⚠️ bot admin emas — obunani tekshira olmaydi'}",
                    messages.SUCCESS if ok else messages.WARNING,
                )
            except TelegramError as exc:
                self.message_user(request, f"{ch.title}: ❌ {exc}", messages.ERROR)


@admin.register(TelegramLink)
class TelegramLinkAdmin(admin.ModelAdmin):
    list_display = ("user", "telegram_id", "tg_username", "is_subscribed", "ever_verified", "checked_at")
    list_filter = ("is_subscribed", "ever_verified")
    search_fields = ("user__username", "user__last_name", "tg_username", "telegram_id")
    readonly_fields = ("token", "linked_at", "checked_at", "missing_channels")
    actions = ["recheck"]

    @admin.action(description="Obunani hozir qayta tekshirish")
    def recheck(self, request, queryset):
        n = 0
        for link in queryset:
            check_link(link)
            n += 1
        self.message_user(request, f"{n} ta foydalanuvchi tekshirildi.")
