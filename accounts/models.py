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
    user = models.OneToOneField(
        "accounts.User", verbose_name="Platformadagi hisobi (login)", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="tutor_profile",
    )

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
    class Role(models.TextChoices):
        STUDENT = "student", "Talaba"
        TUTOR = "tutor", "Tyutor"
        DEAN = "dean", "Dekan (dekanat)"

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

    # Hujjat oxiridagi imzolar. Bo'sh bo'lsa — fakultet/tyutor/ism-familiyadan avtomatik olinadi.
    sig_dean = models.CharField("Fakultet dekani (imzo)", max_length=120, blank=True)
    sig_deputy = models.CharField("Dekan o‘rinbosari (imzo)", max_length=120, blank=True)
    sig_tutor = models.CharField("Tyutor (imzo)", max_length=120, blank=True)
    sig_student = models.CharField("Talaba (imzo)", max_length=120, blank=True)
    managed_faculty = models.ForeignKey(
        Faculty, verbose_name="Statistikani ko‘radigan fakulteti (dekanat)", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="managers",
        help_text="Dekanat xodimi uchun: statistika sahifasida faqat shu fakultet ko‘rinadi. "
                  "Bo‘sh bo‘lsa — admin (is_staff) barcha fakultetlarni ko‘radi.",
    )

    role = models.CharField("Rol", max_length=10, choices=Role.choices, default=Role.STUDENT, db_index=True)
    must_change_password = models.BooleanField(
        "Birinchi kirishda parolni almashtirsin", default=False,
        help_text="Admin bergan parol bilan kirgach, foydalanuvchi o‘z parolini o‘rnatishi shart.",
    )

    class Meta:
        verbose_name = "Foydalanuvchi"
        verbose_name_plural = "Foydalanuvchilar"

    @property
    def is_student(self):
        return (self.role == self.Role.STUDENT and not self.is_staff and not self.is_superuser
                and not self.managed_faculty_id)

    @property
    def is_tutor(self):
        return self.role == self.Role.TUTOR and hasattr(self, "tutor_profile")

    @property
    def is_dean(self):
        # managed_faculty belgilangan har qanday (tyutor bo'lmagan) hisob — dekanat
        return bool(self.managed_faculty_id) and self.role != self.Role.TUTOR

    @property
    def is_reviewer_area(self):
        """Tekshiruv paneliga kira oladimi (tyutor, dekan yoki admin)."""
        return self.is_tutor or self.is_dean or self.is_staff or self.is_superuser

    @property
    def full_name(self):
        return f"{self.last_name} {self.first_name}".strip() or self.username

    @property
    def signature(self):
        return short_name(self.first_name, self.last_name)

    # --- avtomatik qiymatlar (profil ma'lumotlaridan)
    @property
    def auto_dean_signature(self):
        return self.faculty.dean_name if self.faculty else ""

    @property
    def auto_deputy_signature(self):
        return self.faculty.deputy_dean_name if self.faculty else ""

    @property
    def auto_tutor_signature(self):
        return self.tutor.signature if self.tutor else ""

    # --- hujjatga yoziladigan qiymatlar: talaba kiritgani, bo'lmasa avtomatik
    @property
    def dean_signature(self):
        return self.sig_dean or self.auto_dean_signature

    @property
    def deputy_signature(self):
        return self.sig_deputy or self.auto_deputy_signature

    @property
    def tutor_signature(self):
        return self.sig_tutor or self.auto_tutor_signature

    @property
    def student_signature(self):
        return self.sig_student or self.signature

    @property
    def initials(self):
        a = (self.first_name[:1] + self.last_name[:1]).upper()
        return a or self.username[:2].upper()

    @property
    def profile_complete(self):
        return all([self.first_name, self.last_name, self.phone, self.faculty_id, self.tutor_id, self.course])


def can_view_stats(user):
    """Statistika: superuser/staff (hammasi), dekanat (o'z fakulteti), tyutor (o'z talabalari)."""
    return bool(user.is_authenticated and (user.is_staff or user.is_superuser or user.managed_faculty_id
                                           or user.is_tutor))
