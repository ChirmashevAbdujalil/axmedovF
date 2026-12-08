"""Boshlang'ich ma'lumotlarni (fakultetlar, tyutorlar, yo'nalishlar, o'quv yillari) yuklash.

    python manage.py load_initial                 # data/initial.json
    python manage.py load_initial boshqa.json

Takroriy ishga tushirish xavfsiz: mavjud yozuvlar yangilanadi, hech narsa o'chirilmaydi.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Faculty, Tutor
from reports.models import AcademicYear, Direction


class Command(BaseCommand):
    help = "data/initial.json dan fakultet, tyutor, yo‘nalish va o‘quv yillarini yuklaydi"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default=str(Path(settings.BASE_DIR) / "data" / "initial.json"))

    @transaction.atomic
    def handle(self, *args, path, **opts):
        p = Path(path)
        if not p.exists():
            raise CommandError(f"Fayl topilmadi: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))

        for y in data.get("academic_years", []):
            AcademicYear.objects.update_or_create(
                name=y["name"], defaults={"is_active": y.get("is_active", True), "is_default": y.get("is_default", False)}
            )

        f_count = t_count = 0
        for i, f in enumerate(data.get("faculties", [])):
            fac, _ = Faculty.objects.update_or_create(
                name=f["name"].strip(),
                defaults={
                    "dean_name": f.get("dean_name", ""),
                    "deputy_dean_name": f.get("deputy_dean_name", ""),
                    "order": f.get("order", i),
                },
            )
            f_count += 1
            for t in f.get("tutors", []):
                Tutor.objects.update_or_create(
                    faculty=fac,
                    last_name=t["last_name"].strip(),
                    first_name=t["first_name"].strip(),
                    defaults={"middle_name": t.get("middle_name", "")},
                )
                t_count += 1

        for i, d in enumerate(data.get("directions", [])):
            Direction.objects.update_or_create(
                name=d["name"].strip(),
                defaults={"description": d.get("description", ""), "icon": d.get("icon", "📌"), "order": d.get("order", i)},
            )

        self.stdout.write(self.style.SUCCESS(
            f"Yuklandi: {f_count} fakultet, {t_count} tyutor, "
            f"{len(data.get('directions', []))} yo‘nalish, {len(data.get('academic_years', []))} o‘quv yili"
        ))
