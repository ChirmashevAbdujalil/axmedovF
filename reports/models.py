import uuid

from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class AcademicYear(models.Model):
    name = models.CharField("O‘quv yili", max_length=20, unique=True, help_text="Masalan: 2026-2027")
    is_active = models.BooleanField("Faol (hujjat qo‘shish mumkin)", default=True)
    is_default = models.BooleanField("Standart tanlov", default=False)

    class Meta:
        ordering = ["-name"]
        verbose_name = "O‘quv yili"
        verbose_name_plural = "O‘quv yillari"

    def __str__(self):
        return self.name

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


class Entry(models.Model):
    """Bitta tadbir haqida ma'lumot = umumiy hujjatdagi bitta sahifa."""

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
