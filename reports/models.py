import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.db.models.signals import post_delete
from django.dispatch import receiver


class AcademicYear(models.Model):
    name = models.CharField("O‘quv yili", max_length=20, unique=True, help_text="Masalan: 2026-2027")
    is_active = models.BooleanField("Faol (hujjat qo‘shish mumkin)", default=True)
    is_default = models.BooleanField("Standart tanlov", default=False)
    review_starts_at = models.DateTimeField(
        "Tasdiqlash boshlanadi", null=True, blank=True,
        help_text="Shu vaqtdan boshlab tyutorlar talabalar sahifalarini tasdiqlay yoki rad eta oladi. "
                  "Bu vaqtgacha talabalarga tasdiqlash haqida hech narsa ko‘rinmaydi. Bo‘sh — tasdiqlash boshlanmagan.",
    )
    review_ends_at = models.DateTimeField(
        "Tasdiqlash tugaydi", null=True, blank=True,
        help_text="Ixtiyoriy. Bu vaqtdan keyin tyutorlar qarorni o‘zgartira olmaydi.",
    )

    class Meta:
        ordering = ["-name"]
        verbose_name = "O‘quv yili"
        verbose_name_plural = "O‘quv yillari"

    def __str__(self):
        return self.name

    @property
    def review_visible(self):
        """Tasdiqlash boshlandimi — talabalarga statuslar va hujjatdagi belgilar ko'rinadimi."""
        return bool(self.review_starts_at and timezone.now() >= self.review_starts_at)

    @property
    def review_open(self):
        """Tyutor hozir qaror qabul qila oladimi."""
        return self.review_visible and (not self.review_ends_at or timezone.now() <= self.review_ends_at)

    @property
    def review_state(self):
        if not self.review_starts_at:
            return "not_set"
        if not self.review_visible:
            return "scheduled"
        return "open" if self.review_open else "closed"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            AcademicYear.objects.exclude(pk=self.pk).update(is_default=False)


class Direction(models.Model):
    """Ijtimoiy faollik yo'nalishi (baholash mezoni) — admin kiritadi."""

    name = models.CharField("Yo‘nalish nomi", max_length=200, unique=True)
    description = models.TextField(
        "Talabalar uchun izoh",
        blank=True,
        help_text="Bu yo‘nalishda qanday hujjatlar yig‘ish kerakligi haqida qisqa tavsiya.",
    )
    icon = models.CharField("Emoji belgi", max_length=8, blank=True, default="📌")
    order = models.PositiveIntegerField("Tartib", default=0)
    is_active = models.BooleanField("Faol", default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Ijtimoiy faollik yo‘nalishi"
        verbose_name_plural = "Ijtimoiy faollik yo‘nalishlari"

    def __str__(self):
        return self.name


CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # 0/O, 1/I/L kabi chalkash belgilarsiz


def new_verify_code():
    """6 belgili, harf va raqam aralash noyob kod (masalan: K7P2QX)."""
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if any(c.isdigit() for c in code) and any(c.isalpha() for c in code) \
                and not Entry.objects.filter(verify_code=code).exists():
            return code


class Entry(models.Model):
    """Bitta tadbir haqida ma'lumot = umumiy hujjatdagi bitta sahifa."""

    class Status(models.TextChoices):
        PENDING = "pending", "Tekshirilmoqda"
        APPROVED = "approved", "Tasdiqlangan"
        REJECTED = "rejected", "Rad etilgan"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entries")
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name="entries", verbose_name="O‘quv yili")
    direction = models.ForeignKey(Direction, on_delete=models.PROTECT, related_name="entries", verbose_name="Yo‘nalish")
    title = models.CharField("Hujjat sarlavhasi", max_length=400)
    summary = models.TextField("Umumiy ma’lumot")
    event_name = models.CharField("Tadbir nomi", max_length=300)
    event_place = models.CharField("Tadbir o‘tkazilgan joy", max_length=300)
    role = models.CharField("Tadbirni tashkil etishdagi o‘rni", max_length=400)
    link = models.URLField("Link", max_length=500, blank=True)
    event_date = models.DateField("Tadbir sanasi", null=True, blank=True)
    # Umumiy hujjatdagi sahifa tartibi (talaba sudrab o'zgartira oladi)
    position = models.PositiveIntegerField("Tartib", default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Tyutor tekshiruvi
    status = models.CharField("Holati", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    review_comment = models.TextField("Tyutor izohi", blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Tekshirgan", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reviewed_entries",
    )
    reviewed_at = models.DateTimeField("Tekshirilgan vaqt", null=True, blank=True)
    verify_code = models.CharField("Tekshirish kodi", max_length=6, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["position", "created_at", "id"]
        verbose_name = "Hujjat (tadbir)"
        verbose_name_plural = "Hujjatlar (tadbirlar)"
        indexes = [models.Index(fields=["user", "year", "direction"])]

    def __str__(self):
        return self.title

    @property
    def word_count(self):
        return len(self.summary.split())

    def siblings(self):
        """Shu talaba, o'quv yili va yo'nalishdagi barcha sahifalar (umumiy hujjat)."""
        return Entry.objects.filter(user_id=self.user_id, year_id=self.year_id, direction_id=self.direction_id)

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED

    def approve(self, by, comment=""):
        self.status = self.Status.APPROVED
        self.review_comment = comment
        self.reviewed_by = by
        self.reviewed_at = timezone.now()
        self.verify_code = new_verify_code()

    def reject(self, by, comment):
        self.status = self.Status.REJECTED
        self.review_comment = comment
        self.reviewed_by = by
        self.reviewed_at = timezone.now()
        self.verify_code = None

    def reset_review(self):
        """Talaba sahifani o'zgartirsa — tasdiq bekor bo'ladi va qayta tekshiruvga tushadi (izoh saqlanadi)."""
        self.status = self.Status.PENDING
        self.verify_code = None

    def move_to_end(self):
        last = self.siblings().exclude(pk=self.pk).aggregate(m=models.Max("position"))["m"]
        self.position = (last or 0) + 1


def image_path(instance, filename):
    return f"entries/{instance.entry.user_id}/{uuid.uuid4().hex}.jpg"


class EntryImage(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=image_path)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Rasm"
        verbose_name_plural = "Rasmlar"


@receiver(post_delete, sender=EntryImage)
def _cleanup_image_file(sender, instance, **kwargs):
    """Rasm (yoki uning hujjati) o'chirilsa, diskdagi fayl ham o'chadi."""
    if instance.image:
        instance.image.storage.delete(instance.image.name)
