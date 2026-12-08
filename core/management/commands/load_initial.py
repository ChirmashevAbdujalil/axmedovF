"""Boshlang'ich ma'lumotlarni (fakultetlar, tyutorlar, yo'nalishlar, o'quv yillari) yuklash.

    python manage.py load_initial                 # data/initial.json
    python manage.py load_initial boshqa.json

Takroriy ishga tushirish xavfsiz: mavjud yozuvlar yangilanadi, hech narsa o'chirilmaydi.

    python manage.py load_initial --sync

--sync: faylda YO'Q fakultet va tyutorlar o'chirilmaydi, balki "faol emas" qilinadi
(ro'yxatda chiqmaydi, lekin ularga bog'langan talabalar ma'lumoti saqlanadi).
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
        parser.add_argument("--sync", action="store_true", help="Faylda yo‘q fakultet/tyutorlarni faol emas qilish")

    @transaction.atomic
    def handle(self, *args, path, sync=False, **opts):
        p = Path(path)
        if not p.exists():
            raise CommandError(f"Fayl topilmadi: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))

        for y in data.get("academic_years", []):
            AcademicYear.objects.update_or_create(
                name=y["name"], defaults={"is_active": y.get("is_active", True), "is_default": y.get("is_default", False)}
            )

        f_count = t_count = 0
        seen_faculties, seen_tutors = set(), set()
        for i, f in enumerate(data.get("faculties", [])):
            defaults = {"order": f.get("order", i), "is_active": True}
            # Bo'sh imzo maydonlari admin paneldan kiritilgan qiymatni o'chirib yubormasin
            for key in ("dean_name", "deputy_dean_name"):
                if f.get(key):
                    defaults[key] = f[key]
            fac, _ = Faculty.objects.update_or_create(name=f["name"].strip(), defaults=defaults)
            seen_faculties.add(fac.pk)
            f_count += 1
            for t in f.get("tutors", []):
                tutor, _ = Tutor.objects.update_or_create(
                    faculty=fac,
                    last_name=t["last_name"].strip(),
                    first_name=t["first_name"].strip(),
                    defaults={
                        "middle_name": t.get("middle_name", ""),
                        "phone": t.get("phone", ""),
                        "is_active": True,
                    },
                )
                seen_tutors.add(tutor.pk)
                t_count += 1

        if sync:
            off_f = Faculty.objects.exclude(pk__in=seen_faculties).update(is_active=False)
            off_t = Tutor.objects.exclude(pk__in=seen_tutors).update(is_active=False)
            self.stdout.write(f"--sync: {off_f} fakultet va {off_t} tyutor faol emas qilindi")

        for i, d in enumerate(data.get("directions", [])):
            Direction.objects.update_or_create(
                name=d["name"].strip(),
                defaults={"description": d.get("description", ""), "icon": d.get("icon", "📌"), "order": d.get("order", i)},
            )

        self.stdout.write(self.style.SUCCESS(
            f"Yuklandi: {f_count} fakultet, {t_count} tyutor, "
            f"{len(data.get('directions', []))} yo‘nalish, {len(data.get('academic_years', []))} o‘quv yili"
        ))
