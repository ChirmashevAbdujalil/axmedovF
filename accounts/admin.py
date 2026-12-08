import csv

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.http import HttpResponse

from .models import Faculty, Tutor, User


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

    @admin.display(description="Tyutorlar")
    def tutor_count(self, obj):
        return obj.tutors.count()

    @admin.display(description="Talabalar")
    def student_count(self, obj):
        return obj.students.count()


@admin.register(Tutor)
class TutorAdmin(admin.ModelAdmin):
    list_display = ("__str__", "faculty", "signature", "phone", "student_count", "is_active")
    list_filter = ("faculty", "is_active")
    search_fields = ("last_name", "first_name", "phone")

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
    list_display = ("username", "last_name", "first_name", "phone", "faculty", "tutor", "course", "is_staff")
    list_filter = ("faculty", "course", "is_staff", "is_active")
    search_fields = ("username", "first_name", "last_name", "phone")
    actions = [export_csv]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Talaba ma’lumotlari", {"fields": ("phone", "faculty", "tutor", "course", "group", "avatar")}),
        ("Dekanat statistikasi", {"fields": ("managed_faculty",)}),
    )
