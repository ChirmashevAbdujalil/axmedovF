from django.contrib import admin
from django.http import HttpResponse

from .docgen import build_docx
from .models import AcademicYear, Direction, Entry, EntryImage


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "is_default")
    list_editable = ("is_active", "is_default")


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
    qs = queryset.select_related("direction", "user__faculty", "user__tutor").prefetch_related("images")
    data = build_docx(qs.order_by("user_id", "direction__order", "position", "created_at"))
    resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    resp["Content-Disposition"] = 'attachment; filename="hujjatlar.docx"'
    return resp


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "direction", "year", "created_at")
    list_filter = ("year", "direction", "user__faculty")
    search_fields = ("title", "event_name", "user__username", "user__last_name")
    date_hierarchy = "created_at"
    inlines = [EntryImageInline]
    actions = [export_docx]
    autocomplete_fields = ("user",)
