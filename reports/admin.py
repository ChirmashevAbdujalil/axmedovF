from django.contrib import admin
from django.http import HttpResponse

from .docgen import build_docx
from .models import AcademicYear, Direction, Entry, EntryImage


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "is_default", "review_starts_at", "review_ends_at", "review_status")
    list_editable = ("is_active", "is_default")
    fieldsets = (
        (None, {"fields": ("name", "is_active", "is_default")}),
        ("Tyutor tasdiqlashi", {
            "fields": ("review_starts_at", "review_ends_at"),
            "description": "Faqat administrator belgilaydi. Boshlanish vaqtigacha tyutorlar qaror qabul qila olmaydi, "
                           "talabalarga esa tasdiqlash haqida hech narsa ko‘rinmaydi (hujjatda belgi ham chiqmaydi). "
                           "Vaqt kelgach: tyutorlar tasdiqlaydi/rad etadi, talabalar natijani va izohni ko‘radi, "
                           "hujjat sahifalari pastida tekshirish kodi yoki “TASDIQLANMAGAN” yozuvi chiqadi.",
        }),
    )

    @admin.display(description="Tasdiqlash holati")
    def review_status(self, obj):
        return {"not_set": "— belgilanmagan", "scheduled": "⏳ kutilmoqda", "open": "✅ davom etmoqda",
                "closed": "🔒 tugagan"}[obj.review_state]


@admin.register(Direction)
class DirectionAdmin(admin.ModelAdmin):
    list_display = ("icon", "name", "order", "is_active", "entry_count")
    list_display_links = ("name",)
    list_editable = ("order", "is_active")
    search_fields = ("name",)

    @admin.display(description="Hujjatlar")
    def entry_count(self, obj):
        return obj.entries.count()


class EntryImageInline(admin.TabularInline):
    model = EntryImage
    extra = 0


@admin.action(description="Tanlanganlarni bitta Word hujjat qilib yuklash")
def export_docx(modeladmin, request, queryset):
    qs = queryset.select_related("direction", "year", "reviewed_by", "user__faculty", "user__tutor").prefetch_related("images")
    data = build_docx(qs.order_by("user_id", "direction__order", "position", "created_at"))
    resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    resp["Content-Disposition"] = 'attachment; filename="hujjatlar.docx"'
    return resp


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "direction", "year", "status", "verify_code", "created_at")
    list_filter = ("status", "year", "direction", "user__faculty")
    search_fields = ("title", "event_name", "user__username", "user__last_name", "verify_code")
    readonly_fields = ("verify_code", "reviewed_by", "reviewed_at")
    date_hierarchy = "created_at"
    inlines = [EntryImageInline]
    actions = [export_docx]
    autocomplete_fields = ("user",)
