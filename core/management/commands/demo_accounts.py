"""Platformani sinab ko'rish uchun demo akkauntlar (dekan, tyutor, 3 talaba).

    python manage.py demo_accounts                   # yaratish (qayta ishga tushirsa — parol tiklanadi)
    python manage.py demo_accounts --start-review    # + tasdiqlashni hozirdan boshlash
    python manage.py demo_accounts --delete          # hammasini o'chirish

Hamma demo loginlar "demo." bilan boshlanadi, paroli bir xil (standart: Demo12345!).
Demo tyutor ro'yxatlarda ko'rinmaydi (faol emas), demo talabalarning hujjatlari
faqat shu tyutorga tegishli. Demo dekan esa tanlangan fakultetning HAMMA talabalarini
ko'radi — shuning uchun haqiqiy saytda (DEBUG=False) faqat --force bilan ishlaydi.
"""
import io
from datetime import datetime, timezone as dt_tz

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Faculty, Tutor, User
from reports.models import AcademicYear, Direction, Entry, EntryImage
from tg.models import TelegramLink

PREFIX = "demo."
DEMO_MARK = "(demo)"  # demo tyutor yozuvini ajratish uchun (otasining ismi maydonida)
# Demo talabalar uchun Telegram tekshiruvi qayta so'ralmasin (soxta ID bilan bot rad etadi)
FAR_FUTURE = datetime(2099, 1, 1, tzinfo=dt_tz.utc)

STUDENTS = [
    ("talaba1", "Aziz", "Karimov", "2", 3),
    ("talaba2", "Dilnoza", "Yusupova", "3", 2),
    ("talaba3", "Jasur", "Toshmatov", "1", 1),
]
TEXT = (
    "Institutimizda “Kitobxonlik — kelajak poydevori” shiori ostida keng ko‘lamli tadbir bo‘lib o‘tdi. "
    "Tadbirda talabalar o‘zlari o‘qigan kitoblar haqida taqdimotlar qilib, fikr almashdilar. "
    "Men tadbirni tashkil etishda faol ishtirok etib, ssenariy tayyorlash va mehmonlarni kutib olish "
    "ishlariga mas’ul bo‘ldim.\nTadbir yakunida eng faol kitobxonlar diplom va esdalik sovg‘alari bilan taqdirlandi."
)
TITLES = ["Kitobxonlik kechasi", "“Yosh kitobxon” tanlovi", "Adabiy uchrashuv"]


def _image(seed):
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (900, 600), (40 + seed * 40 % 180, 90, 160))
    d = ImageDraw.Draw(im)
    for i in range(6):
        y = 100 + (seed * 37 + i * 50) % 300
        d.ellipse([i * 150, y, i * 150 + 200, y + 200], fill=(230, 180 - i * 20, 80 + i * 20))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return ContentFile(buf.getvalue(), f"demo{seed}.jpg")


class Command(BaseCommand):
    help = "Sinov uchun demo dekan, tyutor va talabalar yaratadi (yoki --delete bilan o‘chiradi)"

    def add_arguments(self, parser):
        parser.add_argument("--password", default="Demo12345!", help="Hamma demo akkauntlar paroli")
        parser.add_argument("--faculty", help="Fakultet nomi (yoki uning bir qismi). Standart: birinchi faol fakultet")
        parser.add_argument("--start-review", action="store_true",
                            help="Joriy o‘quv yilida tasdiqlashni hozirdan boshlash (sana belgilanmagan bo‘lsa)")
        parser.add_argument("--delete", action="store_true", help="Barcha demo akkauntlar va ularning hujjatlarini o‘chirish")
        parser.add_argument("--force", action="store_true", help="DEBUG=False (haqiqiy sayt) bo‘lsa ham bajarish")

    def handle(self, *args, **opts):
        if opts["delete"]:
            return self.delete()
        if not settings.DEBUG and not opts["force"]:
            raise CommandError(
                "Bu haqiqiy sayt sozlamasi (DJANGO_DEBUG=False). Demo akkauntlarning paroli hammaga ma’lum, "
                "demo dekan esa fakultetning barcha talabalarini ko‘radi. Baribir kerak bo‘lsa: --force"
            )
        self.create(opts)

    # ------------------------------------------------------------------
    @transaction.atomic
    def create(self, opts):
        password = opts["password"]
        faculties = Faculty.objects.filter(is_active=True)
        if opts["faculty"]:
            faculties = faculties.filter(name__icontains=opts["faculty"])
        faculty = faculties.order_by("order", "name").first()
        if not faculty:
            raise CommandError("Fakultet topilmadi. Avval: python manage.py load_initial")
        year = (AcademicYear.objects.filter(is_default=True).first()
                or AcademicYear.objects.filter(is_active=True).first())
        directions = list(Direction.objects.filter(is_active=True)[:2])
        if not year or not directions:
            raise CommandError("O‘quv yili yoki yo‘nalish yo‘q. Avval: python manage.py load_initial")

        def account(username, **fields):
            user = User.objects.filter(username=PREFIX + username).first() or User(username=PREFIX + username)
            for k, v in fields.items():
                setattr(user, k, v)
            user.is_active = True
            user.is_staff = user.is_superuser = False
            user.must_change_password = False
            user.set_password(password)
            user.save()
            return user

        dean = account("dekan", first_name="Demo", last_name="Dekan", role=User.Role.DEAN,
                       managed_faculty=faculty, faculty=faculty)

        tutor = Tutor.objects.filter(faculty=faculty, middle_name=DEMO_MARK).first()
        if not tutor:
            tutor = Tutor.objects.create(faculty=faculty, last_name="Demo", first_name="Tyutor",
                                         middle_name=DEMO_MARK, is_active=False)
        tutor_user = account("tyutor", first_name="Tyutor", last_name="Demo", role=User.Role.TUTOR,
                             faculty=faculty, managed_faculty=None)
        if tutor.user_id != tutor_user.pk:
            tutor.user = tutor_user
            tutor.save(update_fields=["user"])

        rows = [("Dekan", dean, f"{faculty.name} — barcha talabalarni ko‘radi"),
                ("Tyutor", tutor_user, "faqat demo talabalarni tasdiqlaydi / rad etadi")]
        for i, (login, first, last, course, pages) in enumerate(STUDENTS, 1):
            student = account(login, first_name=first, last_name=last, role=User.Role.STUDENT,
                              faculty=faculty, tutor=tutor, managed_faculty=None, course=course,
                              group=f"{20 + i}-24", sig_tutor="Demo T.")
            TelegramLink.objects.update_or_create(user=student, defaults={
                "telegram_id": -900_000_000 - i, "tg_name": f"{first} (demo)", "is_subscribed": True,
                "ever_verified": True, "missing_channels": [], "linked_at": timezone.now(), "checked_at": FAR_FUTURE,
            })
            if not student.entries.exists():
                for j in range(pages):
                    e = Entry(user=student, year=year, direction=directions[j % len(directions)], title=TITLES[j],
                              summary=TEXT, event_name=TITLES[j], event_place="Institut faollar zali",
                              role="Tashkilotchi", link="https://t.me/example/1")
                    e.move_to_end()
                    e.save()
                    for k in range(2 if j == 0 else 1):
                        img = EntryImage(entry=e, order=k)
                        img.image.save(f"demo{i}{j}{k}.jpg", _image(i * 7 + j * 3 + k), save=False)
                        img.save()
            rows.append(("Talaba", student, f"{student.entries.count()} ta sahifa, tyutori — Demo Tyutor"))

        if opts["start_review"] and not year.review_starts_at:
            year.review_starts_at = timezone.now()
            year.save(update_fields=["review_starts_at"])

        self.stdout.write(self.style.SUCCESS(f"\nDemo akkauntlar tayyor (parol hammasida: {password})\n"))
        for role, user, note in rows:
            self.stdout.write(f"  {role:<7} {user.username:<16} {password:<12} {note}")
        state = {"not_set": "sana belgilanmagan (Admin → O‘quv yillari)", "scheduled": "hali boshlanmagan",
                 "open": "OCHIQ", "closed": "tugagan"}[year.review_state]
        self.stdout.write(f"\n  Tasdiqlash ({year}): {state}")
        if year.review_state == "not_set":
            self.stdout.write("  Hozirdan boshlash: python manage.py demo_accounts --start-review")
        self.stdout.write("  O‘chirish:         python manage.py demo_accounts --delete\n")

    # ------------------------------------------------------------------
    @transaction.atomic
    def delete(self):
        users = User.objects.filter(username__startswith=PREFIX)
        n_users = users.count()
        for img in EntryImage.objects.filter(entry__user__in=users):
            img.image.delete(save=False)
        users.delete()
        n_tutors, _ = Tutor.objects.filter(middle_name=DEMO_MARK).delete()
        self.stdout.write(self.style.SUCCESS(f"O‘chirildi: {n_users} ta demo akkaunt, {n_tutors} ta demo tyutor."))
