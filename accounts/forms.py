import io

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from .models import Faculty, Tutor, User, normalize_phone


class StyledMixin:
    """Barcha maydonlarga yagona CSS klass beradi."""

    def _style(self):
        for name, field in self.fields.items():
            w = field.widget
            if isinstance(w, (forms.CheckboxInput, forms.ClearableFileInput, forms.FileInput)):
                continue
            css = "select" if isinstance(w, forms.Select) else "input"
            w.attrs.setdefault("class", css)


def phone_field():
    # Bo'shliqli ko'rinishni ham qabul qiladi: "+998 90 123 45 67" -> clean_phone normallashtiradi
    return forms.CharField(label="Telefon raqam", max_length=20)


class FacultyTutorMixin:
    """Tyutor tanlangan fakultetga tegishli ekanini tekshiradi."""

    def _setup_faculty_tutor(self):
        self.fields["faculty"].queryset = Faculty.objects.filter(is_active=True)
        self.fields["faculty"].empty_label = "— Fakultetni tanlang —"
        self.fields["tutor"].queryset = Tutor.objects.filter(is_active=True).select_related("faculty")
        self.fields["tutor"].empty_label = "— Avval fakultetni tanlang —"
        self.fields["faculty"].required = True
        self.fields["tutor"].required = True
        self.fields["course"].required = True
        self.fields["tutor"].label_from_instance = lambda t: str(t)

    def clean(self):
        data = super().clean()
        faculty, tutor = data.get("faculty"), data.get("tutor")
        if faculty and tutor and tutor.faculty_id != faculty.id:
            self.add_error("tutor", "Bu tyutor tanlangan fakultetga biriktirilmagan.")
        return data

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data.get("phone", ""))
        if not phone:
            raise forms.ValidationError("Telefon raqamni kiriting.")
        if len(phone) != 13 or not phone.startswith("+998"):
            raise forms.ValidationError("Telefon raqam +998 90 123 45 67 ko‘rinishida bo‘lishi kerak.")
        qs = User.objects.filter(phone=phone)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Bu telefon raqam bilan allaqachon ro‘yxatdan o‘tilgan.")
        return phone


class RegisterForm(FacultyTutorMixin, StyledMixin, UserCreationForm):
    phone = phone_field()

    class Meta:
        model = User
        fields = ("username", "last_name", "first_name", "phone", "faculty", "tutor", "course")
        labels = {"username": "Username (login)", "last_name": "Familiya", "first_name": "Ism"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._setup_faculty_tutor()
        for f in ("first_name", "last_name"):
            self.fields[f].required = True
        self.fields["username"].help_text = "Faqat lotin harflari, raqamlar va @ . + - _ belgilari."
        self.fields["password1"].help_text = "Kamida 6 ta belgi."
        self.fields["phone"].widget.attrs.update({"placeholder": "+998 90 123 45 67", "inputmode": "tel"})
        self.fields["username"].widget.attrs.update({"placeholder": "masalan: bobur_yusupov", "autofocus": True})
        self.fields["course"].choices = [("", "— Bosqichni tanlang —")] + list(User.Course.choices)
        self._style()


class LoginForm(StyledMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Username"
        self.fields["username"].widget.attrs.update({"placeholder": "Username", "autofocus": True})
        self.fields["password"].widget.attrs.update({"placeholder": "Parol"})
        self._style()


def process_avatar(uploaded, size=512):
    """Rasmni kvadrat qilib qirqadi va siqadi."""
    img = Image.open(uploaded)
    img = ImageOps.exif_transpose(img).convert("RGB")
    img = ImageOps.fit(img, (size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88, optimize=True)
    return ContentFile(buf.getvalue(), name="avatar.jpg")


class ProfileForm(FacultyTutorMixin, StyledMixin, forms.ModelForm):
    remove_avatar = forms.BooleanField(label="Rasmni o‘chirish", required=False)
    phone = phone_field()

    class Meta:
        model = User
        fields = (
            "last_name", "first_name", "phone", "faculty", "tutor", "course", "group", "avatar",
            "sig_dean", "sig_deputy", "sig_tutor", "sig_student",
        )
        widgets = {"avatar": forms.FileInput(attrs={"accept": "image/*"})}
        labels = {"last_name": "Familiya", "first_name": "Ism"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._setup_faculty_tutor()
        for f in ("first_name", "last_name"):
            self.fields[f].required = True
        self.fields["group"].widget.attrs["placeholder"] = "masalan: 12-23"
        user = self.instance
        autos = {
            "sig_dean": user.auto_dean_signature,
            "sig_deputy": user.auto_deputy_signature,
            "sig_tutor": user.auto_tutor_signature,
            "sig_student": user.signature,
        }
        for name, auto in autos.items():
            f = self.fields[name]
            f.label = f.label.replace(" (imzo)", "")
            f.widget.attrs.update({"placeholder": auto or "masalan: S.Ahmadjonov", "form": "profile-form"})
            f.help_text = f"Bo‘sh qoldirsangiz: <b>{auto}</b> (avtomatik)" if auto else "Masalan: S.Ahmadjonov"
        self.fields["course"].choices = [("", "— Bosqichni tanlang —")] + list(User.Course.choices)
        self._style()

    def clean_avatar(self):
        f = self.cleaned_data.get("avatar")
        if f and hasattr(f, "content_type"):
            if f.size > 8 * 1024 * 1024:
                raise forms.ValidationError("Rasm hajmi 8 MB dan oshmasin.")
            try:
                return process_avatar(f)
            except Exception:
                raise forms.ValidationError("Rasm faylini o‘qib bo‘lmadi.")
        return f

    def _clean_sig(self, name):
        return " ".join(self.cleaned_data.get(name, "").split())

    def clean_sig_dean(self):
        return self._clean_sig("sig_dean")

    def clean_sig_deputy(self):
        return self._clean_sig("sig_deputy")

    def clean_sig_tutor(self):
        return self._clean_sig("sig_tutor")

    def clean_sig_student(self):
        return self._clean_sig("sig_student")

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("remove_avatar") and user.avatar:
            user.avatar.delete(save=False)
            user.avatar = None
        if commit:
            user.save()
        return user


class StyledPasswordChangeForm(StyledMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
