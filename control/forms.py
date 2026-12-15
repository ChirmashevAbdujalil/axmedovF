from django import forms

from accounts.forms import StyledMixin
from accounts.models import Faculty, Tutor, User, normalize_phone, phone_validator
from reports.models import AcademicYear, Direction
from tg.models import Channel

DT_FORMAT = "%Y-%m-%dT%H:%M"


def dt_field(label, help_text=""):
    return forms.DateTimeField(
        label=label, required=False, help_text=help_text, input_formats=[DT_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input"}, format=DT_FORMAT),
    )


class Styled(StyledMixin):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class ReviewPeriodForm(Styled, forms.ModelForm):
    """Tyutor tasdiqlashi muddati — faqat superadmin belgilaydi."""

    review_starts_at = dt_field("Boshlanish vaqti", "Shu vaqtgacha talabalarga hech narsa ko‘rinmaydi, tyutor tugmalari o‘chiq.")
    review_ends_at = dt_field("Tugash vaqti (ixtiyoriy)", "Bo‘sh qoldirilsa — muddatsiz davom etadi.")

    class Meta:
        model = AcademicYear
        fields = ["review_starts_at", "review_ends_at"]

    def clean(self):
        data = super().clean()
        start, end = data.get("review_starts_at"), data.get("review_ends_at")
        if end and not start:
            self.add_error("review_starts_at", "Avval boshlanish vaqtini belgilang.")
        if start and end and end <= start:
            self.add_error("review_ends_at", "Tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak.")
        return data


class YearForm(ReviewPeriodForm):
    class Meta:
        model = AcademicYear
        fields = ["name", "is_active", "is_default", "review_starts_at", "review_ends_at"]


class DirectionForm(Styled, forms.ModelForm):
    class Meta:
        model = Direction
        fields = ["icon", "name", "description", "order", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class FacultyForm(Styled, forms.ModelForm):
    class Meta:
        model = Faculty
        fields = ["name", "dean_name", "deputy_dean_name", "order", "is_active"]


class PhoneCleanMixin:
    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data.get("phone", ""))
        if phone:
            phone_validator(phone)
        return phone


class TutorForm(PhoneCleanMixin, Styled, forms.ModelForm):
    phone = forms.CharField(label="Telefon raqam", max_length=20, required=False,
                            widget=forms.TextInput(attrs={"placeholder": "+998901234567"}))

    class Meta:
        model = Tutor
        fields = ["faculty", "last_name", "first_name", "middle_name", "phone", "is_active"]


class UserForm(PhoneCleanMixin, Styled, forms.ModelForm):
    phone = forms.CharField(label="Telefon raqam", max_length=20, required=False)

    class Meta:
        model = User
        fields = ["last_name", "first_name", "username", "phone", "role", "managed_faculty",
                  "faculty", "tutor", "course", "group", "is_active", "must_change_password"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tutor"].queryset = Tutor.objects.select_related("faculty")
        self.fields["tutor"].label_from_instance = lambda t: f"{t} — {t.faculty.name}"
        self.fields["managed_faculty"].help_text = "Faqat “Dekan” roli uchun: qaysi fakultet ma’lumotlarini ko‘radi."

    def clean(self):
        data = super().clean()
        if data.get("role") == User.Role.DEAN and not data.get("managed_faculty"):
            self.add_error("managed_faculty", "Dekan uchun fakultetni tanlang.")
        if data.get("role") != User.Role.DEAN:
            data["managed_faculty"] = None
        tutor, faculty = data.get("tutor"), data.get("faculty")
        if tutor and faculty and tutor.faculty_id != faculty.pk:
            self.add_error("tutor", "Tyutor tanlangan fakultetga tegishli emas.")
        return data


class ChannelForm(Styled, forms.ModelForm):
    class Meta:
        model = Channel
        fields = ["title", "chat_id", "url", "order", "is_active"]
