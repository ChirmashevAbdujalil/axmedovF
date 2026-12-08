import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


class Channel(models.Model):
    title = models.CharField("Kanal nomi", max_length=150)
    chat_id = models.CharField(
        "Kanal ID yoki username",
        max_length=100,
        unique=True,
        help_text="Masalan: @kanal_nomi yoki -1001234567890. Bot ushbu kanalda ADMIN bo‘lishi shart.",
    )
    url = models.URLField("Kanal havolasi", help_text="Masalan: https://t.me/kanal_nomi")
    is_active = models.BooleanField("Faol (majburiy obuna)", default=True)
    order = models.PositiveIntegerField("Tartib", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Telegram kanal"
        verbose_name_plural = "Telegram kanallar (majburiy obuna)"

    def __str__(self):
        return self.title


def new_token():
    return secrets.token_urlsafe(16)


class TelegramLink(models.Model):
    """Platforma foydalanuvchisi <-> Telegram akkaunt bog'lanishi va obuna holati.

    Foydalanuvchi kanaldan chiqsa ham bu yozuv va uning hujjatlari O‘CHIRILMAYDI —
    faqat `is_subscribed` False bo'ladi va funksiyalar vaqtincha yopiladi.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="telegram")
    token = models.CharField(max_length=64, unique=True, default=new_token)
    telegram_id = models.BigIntegerField("Telegram ID", null=True, blank=True, unique=True)
    tg_username = models.CharField("Telegram username", max_length=64, blank=True)
    tg_name = models.CharField("Telegram ismi", max_length=150, blank=True)
    is_subscribed = models.BooleanField("Barcha kanallarga a’zo", default=False)
    missing_channels = models.JSONField("A’zo bo‘lmagan kanallar", default=list, blank=True)
    linked_at = models.DateTimeField("Bog‘langan vaqt", null=True, blank=True)
    checked_at = models.DateTimeField("Oxirgi tekshiruv", null=True, blank=True)
    ever_verified = models.BooleanField("Avval tasdiqlangan", default=False)

    class Meta:
        verbose_name = "Telegram bog‘lanish"
        verbose_name_plural = "Telegram bog‘lanishlar"

    def __str__(self):
        return f"{self.user} ↔ {self.telegram_id or '—'}"

    @property
    def is_linked(self):
        return self.telegram_id is not None

    def regenerate_token(self):
        self.token = new_token()
        self.save(update_fields=["token"])

    def needs_recheck(self):
        if not self.checked_at:
            return True
        age = (timezone.now() - self.checked_at).total_seconds()
        return age >= settings.TELEGRAM_RECHECK_SECONDS
