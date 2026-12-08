import re

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


def short_name(first_name: str, last_name: str) -> str:
    """'Bobur', 'Yusupov' -> 'B.Yusupov' (namunadagi imzo ko'rinishi)."""
    first_name = (first_name or "").strip()
    last_name = (last_name or "").strip()
    if first_name and last_name:
        return f"{first_name[0].upper()}.{last_name}"
    return last_name or first_name


class Faculty(models.Model):
    name = models.CharField("Fakultet nomi", max_length=255, unique=True)
    dean_name = models.CharField(
        "Fakultet dekani (imzo uchun)",
        max_length=120,
        blank=True,
        help_text="Hujjatda shunday yoziladi, masalan: S.Ahmadjonov",
    )
    deputy_dean_name = models.CharField(
        "Yoshlar bilan ishlash bo‘yicha dekan o‘rinbosari (imzo uchun)",
        max_length=120,
        blank=True,
        help_text="Masalan: G.Yusupova",
    )
    order = models.PositiveIntegerField("Tartib", default=0)
    is_active = models.BooleanField("Faol", default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Fakultet"
        verbose_name_plural = "Fakultetlar"

    def __str__(self):
        return self.name


class Tutor(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name="tutors", verbose_name="Fakultet")
    last_name = models.CharField("Familiya", max_length=80)
    first_name = models.CharField("Ism", max_length=80)
    middle_name = models.CharField("Otasining ismi", max_length=80, blank=True)
    phone = models.CharField("Telefon raqam", max_length=13, blank=True)
    is_active = models.BooleanField("Faol", default=True)

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = "Tyutor"
        verbose_name_plural = "Tyutorlar"

    def __str__(self):
        return " ".join(x for x in [self.last_name, self.first_name, self.middle_name] if x)

    @property
    def signature(self):
        return short_name(self.first_name, self.last_name)


phone_validator = RegexValidator(
    regex=r"^\+998\d{9}$",
    message="Telefon raqam +998901234567 ko‘rinishida bo‘lishi kerak.",
)


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits if digits else ""


def avatar_path(instance, filename):
    ext = (filename.rsplit(".", 1)[-1] or "jpg").lower()
    return f"avatars/{instance.pk or 'new'}/avatar.{ext}"


class User(AbstractUser):
    class Course(models.TextChoices):
        C1 = "1", "1-bosqich"
        C2 = "2", "2-bosqich"
        C3 = "3", "3-bosqich"
        C4 = "4", "4-bosqich"
        MASTER = "M", "Magistratura"

    phone = models.CharField("Telefon raqam", max_length=13, blank=True, validators=[phone_validator])
    faculty = models.ForeignKey(
        Faculty, on_delete=models.SET_NULL, null=True, blank=True, related_name="students", verbose_name="Fakultet"
    )
    tutor = models.ForeignKey(
        Tutor, on_delete=models.SET_NULL, null=True, blank=True, related_name="students", verbose_name="Tyutor"
    )
    course = models.CharField("Bosqich", max_length=1, choices=Course.choices, blank=True)
    group = models.CharField("Guruh", max_length=40, blank=True)
    avatar = models.ImageField("Profil rasmi", upload_to=avatar_path, blank=True)

    class Meta:
        verbose_name = "Talaba"
        verbose_name_plural = "Talabalar"

    @property
    def full_name(self):
        return f"{self.last_name} {self.first_name}".strip() or self.username

    @property
    def signature(self):
        return short_name(self.first_name, self.last_name)

    @property
    def initials(self):
        a = (self.first_name[:1] + self.last_name[:1]).upper()
        return a or self.username[:2].upper()

    @property
    def profile_complete(self):
        return all([self.first_name, self.last_name, self.phone, self.faculty_id, self.tutor_id, self.course])
