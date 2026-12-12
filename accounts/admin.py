import csv

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone

from .models import Faculty, Tutor, User
from .staff import credentials_xlsx, ensure_dean_account, ensure_tutor_account


def _credentials_response(request, creds):
    if not creds:
        messages.info(request, "Yangi login-parol yaratilmadi: tanlanganlarning hisobi allaqachon bor. "
                               "Parolni yangilash uchun “Parolni yangilash” amalini tanlang.")
        return None
    data = credentials_xlsx(creds, request.build_absolute_uri(reverse("accounts:login")))
    resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="login-parollar_{timezone.localdate():%Y-%m-%d}.xlsx"'
    return resp


def _make_action(kind, reset):
    def action(modeladmin, request, queryset):
        fn = ensure_tutor_account if kind == "tutor" else ensure_dean_account
        creds = [c for c in (fn(obj, reset=reset) for obj in queryset) if c]
        return _credentials_response(request, creds)

    if kind == "tutor":
        label = "🔑 Tanlangan tyutorlarning PAROLINI YANGILASH (eski parol ishlamay qoladi)" if reset \
            else "🔑 Tanlangan tyutorlarga login-parol yaratish (Excel)"
    else:
        label = "🔑 Tanlangan fakultet dekanlarining PAROLINI YANGILASH (eski parol ishlamay qoladi)" if reset \
            else "🔑 Tanlangan fakultetlarga dekan login-paroli yaratish (Excel)"
    action.__name__ = f"{kind}_accounts_{'reset' if reset else 'create'}"
    return admin.action(description=label)(action)


class TutorInline(admin.TabularInline):
    model = Tutor
    extra = 1
    fields = ("last_name", "first_name", "middle_name", "phone", "is_active")


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("name", "dean_name", "deputy_dean_name", "tutor_count", "student_count", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name",)
    inlines = [TutorInline]
    actions = [_make_action("dean", False), _make_action("dean", True)]

    @admin.display(description="Tyutorlar")
    def tutor_count(self, obj):
        return obj.tutors.count()

    @admin.display(description="Talabalar")
    def student_count(self, obj):
        return obj.students.count()


@admin.register(Tutor)
class TutorAdmin(admin.ModelAdmin):
    list_display = ("__str__", "faculty", "signature", "phone", "login", "student_count", "is_active")
    list_filter = ("faculty", "is_active", ("user", admin.EmptyFieldListFilter))
    search_fields = ("last_name", "first_name", "phone")
    autocomplete_fields = ("user",)
    actions = [_make_action("tutor", False), _make_action("tutor", True)]

    @admin.display(description="Login")
    def login(self, obj):
        return obj.user.username if obj.user_id else "—"

    @admin.display(description="Talabalar")
    def student_count(self, obj):
        return obj.students.count()


@admin.action(description="Tanlanganlarni CSV (Excel) ga eksport qilish")
def export_csv(modeladmin, request, queryset):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="talabalar.csv"'
    resp.write("﻿")  # Excel uchun BOM
    w = csv.writer(resp)
    w.writerow(["Username", "Familiya", "Ism", "Telefon", "Fakultet", "Tyutor", "Bosqich", "Guruh", "Hujjatlar soni"])
    for u in queryset.select_related("faculty", "tutor"):
        w.writerow([
            u.username, u.last_name, u.first_name, u.phone, u.faculty or "", u.tutor or "",
            u.get_course_display(), u.group, u.entries.count(),
        ])
    return resp


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "last_name", "first_name", "role", "phone", "faculty", "tutor", "course", "is_staff")
    list_filter = ("role", "faculty", "course", "is_staff", "is_active")
    search_fields = ("username", "first_name", "last_name", "phone")
    actions = [export_csv]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Talaba ma’lumotlari", {"fields": ("phone", "faculty", "tutor", "course", "group", "avatar")}),
        ("Rol va ruxsatlar", {
            "fields": ("role", "managed_faculty", "must_change_password"),
            "description": "Dekan: rol = “Dekan” va fakultetni tanlang — u faqat o‘z fakultetini ko‘radi. "
                           "Tyutor: “Tyutorlar” bo‘limida tyutorni shu hisobga bog‘lang (yoki o‘sha yerdagi "
                           "“login-parol yaratish” amalidan foydalaning).",
        }),
    )
