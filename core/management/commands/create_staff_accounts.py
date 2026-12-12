"""Dekan va tyutorlar uchun login-parollarni yaratib, Excel faylga yozadi.

    python manage.py create_staff_accounts                 # hisobi yo'qlarga yaratish
    python manage.py create_staff_accounts --reset         # hammaning parolini yangilash
    python manage.py create_staff_accounts --only tutors   # faqat tyutorlar
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Faculty, Tutor
from accounts.staff import credentials_xlsx, ensure_dean_account, ensure_tutor_account


class Command(BaseCommand):
    help = "Dekan va tyutorlar uchun login-parol yaratadi va ularni Excel faylga saqlaydi"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Hisobi borlarning ham parolini yangilash")
        parser.add_argument("--only", choices=["deans", "tutors"], help="Faqat dekanlar yoki faqat tyutorlar")
        parser.add_argument("--output", help="Excel fayl nomi (standart: login-parollar_SANA.xlsx)")
        parser.add_argument("--url", default="", help="Kirish sahifasi manzili (faylga yoziladi)")

    def handle(self, *args, **opts):
        creds = []
        if opts["only"] != "tutors":
            for f in Faculty.objects.filter(is_active=True):
                c = ensure_dean_account(f, reset=opts["reset"])
                if c:
                    creds.append(c)
        if opts["only"] != "deans":
            for t in Tutor.objects.filter(is_active=True).select_related("faculty", "user"):
                c = ensure_tutor_account(t, reset=opts["reset"])
                if c:
                    creds.append(c)
        if not creds:
            self.stdout.write("Yangi hisob yaratilmadi — hammasining hisobi bor. Parolni yangilash: --reset")
            return
        out = opts["output"] or f"login-parollar_{timezone.localtime():%Y-%m-%d_%H%M}.xlsx"
        with open(out, "wb") as fh:
            fh.write(credentials_xlsx(creds, opts["url"]))
        deans = sum(1 for c in creds if c.role == "Dekan")
        self.stdout.write(self.style.SUCCESS(
            f"Tayyor: {deans} ta dekan, {len(creds) - deans} ta tyutor. Login-parollar: {out}"
        ))
        self.stdout.write(self.style.WARNING("Bu faylni maxfiy saqlang va tarqatgach o‘chirib tashlang."))
