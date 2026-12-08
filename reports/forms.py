import io

from django import forms
from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import AcademicYear, Direction, Entry


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ("year", "direction", "title", "summary", "event_name", "event_place", "role", "link", "event_date")
        widgets = {
            "title": forms.Textarea(attrs={"rows": 2, "placeholder": "Masalan: Andijon davlat texnika institutida “Zukko kitobxon” intellektual ligasi final o‘yini o‘tkazilganligi haqida"}),
            "summary": forms.Textarea(attrs={"rows": 9, "data-word-limit": settings.REPORT_MAX_SUMMARY_WORDS, "placeholder": "Tadbir haqida umumiy ma’lumot va undagi o‘z ishtirokingiz… Yangi xatboshi uchun Enter bosing."}),
            "event_name": forms.TextInput(attrs={"placeholder": "Masalan: “Zukko kitobxon” intellektual ligasi final o‘yini"}),
            "event_place": forms.TextInput(attrs={"placeholder": "Masalan: Institut asosiy binosi hovlisi"}),
            "role": forms.Textarea(attrs={"rows": 2, "placeholder": "Masalan: Tadbirda tashkilotchi sifatida ishtirok etdim. Hakamlar hay’ati a’zosi sifatida"}),
            "link": forms.URLInput(attrs={"placeholder": "https://t.me/kanal/1524"}),
            "event_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].queryset = AcademicYear.objects.filter(is_active=True)
        self.fields["direction"].queryset = Direction.objects.filter(is_active=True)
        self.fields["year"].empty_label = None
        self.fields["direction"].empty_label = "— Yo‘nalishni tanlang —"
        self.fields["link"].required = False
        for f in self.fields.values():
            w = f.widget
            w.attrs.setdefault("class", "select" if isinstance(w, forms.Select) else "input")

    def clean_summary(self):
        text = self.cleaned_data["summary"].strip()
        n = len(text.split())
        limit = settings.REPORT_MAX_SUMMARY_WORDS
        if n > limit:
            raise forms.ValidationError(f"Umumiy ma’lumot {limit} so‘zdan oshmasligi kerak (hozir: {n} ta).")
        return text

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())


def process_upload(f, max_side=1600):
    """Yuklangan rasmni tekshiradi, aylantiradi (EXIF), kichraytiradi va JPEG qiladi."""
    max_mb = settings.REPORT_MAX_IMAGE_MB
    if f.size > max_mb * 1024 * 1024:
        raise forms.ValidationError(f"“{f.name}” hajmi {max_mb} MB dan katta.")
    try:
        img = Image.open(f)
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise forms.ValidationError(f"“{f.name}” rasm fayli emas yoki buzilgan.")
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, optimize=True)
    return ContentFile(buf.getvalue(), name="img.jpg")
