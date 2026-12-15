"""Superadmin boshqaruv paneli: muddat, ro'yxatlar, almashtirgichlar, loginlar."""
from datetime import timedelta

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Faculty, Tutor, User
from reports.models import AcademicYear, Direction, Entry
from tests import test_platform as tp
from tg.models import Channel


FMT = "%Y-%m-%dT%H:%M"


@override_settings(MEDIA_ROOT=tp.MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot", TELEGRAM_RECHECK_SECONDS=0)
class ControlTests(tp.TestCase):
    setUp_base = tp.PlatformTests.setUp

    def setUp(self):
        self.setUp_base()
        self.admin = User.objects.create_superuser("boss", password="Admin12345!")
        self.client.login(username="boss", password="Admin12345!")

    def post(self, name, *args, data=None, fetch=False, **kw):
        headers = {"HTTP_X_REQUESTED_WITH": "fetch"} if fetch else {}
        return self.client.post(reverse(f"control:{name}", args=args), data or {}, **headers, **kw)

    # ------------------------------------------------------------------ kirish
    def test_superuser_lands_on_control_and_all_pages_open(self):
        self.assertRedirects(self.client.get(reverse("core:dashboard")), reverse("control:home"))
        r = self.client.get(reverse("control:home"))
        self.assertContains(r, "Muddat belgilanmagan")
        self.assertContains(r, 'id="muddat"')
        for name in ("years", "directions", "faculties", "tutors", "users", "channels",
                     "year_add", "direction_add", "faculty_add", "tutor_add", "channel_add"):
            self.assertEqual(self.client.get(reverse(f"control:{name}")).status_code, 200, name)
        for name, obj in (("year_edit", self.year), ("direction_edit", self.dir), ("faculty_edit", self.fac),
                          ("tutor_edit", self.tutor), ("user_edit", self.user), ("channel_edit", self.ch)):
            self.assertEqual(self.client.get(reverse(f"control:{name}", args=[obj.pk])).status_code, 200, name)

    def test_only_superuser(self):
        staff = User.objects.create_user("staff", password="Staff12345!", is_staff=True)
        for user in (self.user, staff):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("control:home")).status_code, 403)
            self.assertEqual(self.post("period", self.year.pk, data={"action": "start_now"}).status_code, 403)
        self.year.refresh_from_db()
        self.assertIsNone(self.year.review_starts_at)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("control:home")).status_code, 302)

    # ------------------------------------------------------------------ muddat
    def test_period_save_start_end_clear(self):
        start = timezone.localtime() + timedelta(days=2)
        end = start + timedelta(days=7)
        r = self.post("period", self.year.pk, data={"action": "save", "review_starts_at": start.strftime(FMT),
                                                    "review_ends_at": end.strftime(FMT)})
        self.assertEqual(r.status_code, 302)
        self.year.refresh_from_db()
        self.assertEqual(self.year.review_state, "scheduled")
        self.assertContains(self.client.get(reverse("control:home")), "Boshlanishiga")

        # tugash boshlanishdan oldin bo'lsa — saqlanmaydi
        self.post("period", self.year.pk, data={"action": "save", "review_starts_at": end.strftime(FMT),
                                                "review_ends_at": start.strftime(FMT)})
        self.year.refresh_from_db()
        self.assertEqual(self.year.review_starts_at.strftime(FMT), start.astimezone(self.year.review_starts_at.tzinfo).strftime(FMT))

        self.post("period", self.year.pk, data={"action": "start_now"})
        self.year.refresh_from_db()
        self.assertEqual(self.year.review_state, "open")
        self.assertTrue(self.year.review_open)

        self.post("period", self.year.pk, data={"action": "end_now"})
        self.year.refresh_from_db()
        self.assertEqual(self.year.review_state, "closed")

        self.post("period", self.year.pk, data={"action": "clear"})
        self.year.refresh_from_db()
        self.assertEqual(self.year.review_state, "not_set")
        self.assertIsNone(self.year.review_ends_at)

    # ------------------------------------------------------------ almashtirgich
    def test_toggle_and_default_year(self):
        r = self.post("toggle", "direction", self.dir.pk, "is_active", fetch=True)
        self.assertEqual(r.json(), {"ok": True, "value": False, "reload": False})
        self.dir.refresh_from_db()
        self.assertFalse(self.dir.is_active)
        self.assertEqual(self.post("toggle", "direction", self.dir.pk, "name", fetch=True).status_code, 400)
        self.assertEqual(self.post("toggle", "user", self.admin.pk, "is_active", fetch=True).status_code, 400)
        y2 = AcademicYear.objects.create(name="2027-2028")
        self.assertTrue(self.post("toggle", "year", y2.pk, "is_default", fetch=True).json()["reload"])
        self.year.refresh_from_db()
        self.assertFalse(self.year.is_default)
        self.assertEqual(self.post("toggle", "year", y2.pk, "is_default", fetch=True).status_code, 400)
        # JS'siz forma ham ishlaydi
        r = self.post("toggle", "user", self.user.pk, "is_active", data={"next": "/boshqaruv/foydalanuvchilar/"})
        self.assertRedirects(r, "/boshqaruv/foydalanuvchilar/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    # ------------------------------------------------------------------ CRUD
    def test_crud_and_delete_guards(self):
        self.post("direction_add", data={"icon": "🎭", "name": "Teatr", "description": "", "order": 5, "is_active": "on"})
        d = Direction.objects.get(name="Teatr")
        self.post("direction_move", d.pk, "up")
        d.refresh_from_db()
        self.assertEqual(d.order, 1)
        self.post("faculty_add", data={"name": "Qurilish", "dean_name": "A.Axmedov", "order": 3, "is_active": "on"})
        fac = Faculty.objects.get(name="Qurilish")
        self.post("tutor_add", data={"faculty": fac.pk, "last_name": "Mamasoliyeva", "first_name": "Mohira",
                                     "phone": "90 123 45 67", "is_active": "on"})
        t = Tutor.objects.get(last_name="Mamasoliyeva")
        self.assertEqual(t.phone, "+998901234567")
        self.post("channel_add", data={"title": "Yangi", "chat_id": "@yangi", "url": "https://t.me/yangi", "order": 1})
        self.assertTrue(Channel.objects.filter(chat_id="@yangi", is_active=False).exists())

        # bog'liq ma'lumoti borlar o'chirilmaydi
        Entry.objects.create(user=self.user, year=self.year, direction=self.dir, title="T", summary="S",
                             event_name="E", event_place="P", role="R")
        self.post("direction_delete", self.dir.pk)
        self.post("tutor_delete", self.tutor.pk)
        self.post("faculty_delete", self.fac.pk)
        self.post("year_delete", self.year.pk)
        self.assertTrue(Direction.objects.filter(pk=self.dir.pk).exists())
        self.assertTrue(Tutor.objects.filter(pk=self.tutor.pk).exists())
        self.assertTrue(Faculty.objects.filter(pk=self.fac.pk).exists())
        self.assertTrue(AcademicYear.objects.filter(pk=self.year.pk).exists())
        # bo'shlari o'chadi
        self.post("tutor_delete", t.pk)
        self.post("direction_delete", d.pk)
        self.assertFalse(Tutor.objects.filter(pk=t.pk).exists())
        self.assertFalse(Direction.objects.filter(pk=d.pk).exists())

    def test_user_edit_makes_dean(self):
        r = self.post("user_edit", self.user.pk, data={
            "last_name": "Yusupov", "first_name": "Bobur", "username": "bobur", "phone": "",
            "role": "dean", "managed_faculty": "", "faculty": self.fac.pk, "tutor": "", "course": "", "group": "",
            "is_active": "on"})
        self.assertContains(r, "Dekan uchun fakultetni tanlang")
        self.post("user_edit", self.user.pk, data={
            "last_name": "Yusupov", "first_name": "Bobur", "username": "bobur", "phone": "",
            "role": "dean", "managed_faculty": self.fac.pk, "faculty": self.fac.pk, "tutor": "", "course": "",
            "group": "", "is_active": "on"})
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_dean)
        # bosh admin hisobini bu yerdan tahrirlab bo'lmaydi
        self.assertRedirects(self.client.get(reverse("control:user_edit", args=[self.admin.pk])), reverse("control:users"))

    # ------------------------------------------------------------------ loginlar
    def test_accounts_and_password_reset(self):
        r = self.post("tutor_account", self.tutor.pk)
        self.assertContains(r, "Parol faqat hozir ko‘rinadi")
        self.tutor.refresh_from_db()
        login = self.tutor.user.username
        password = r.content.decode().split('class="pwd">')[1].split("<")[0]
        self.assertTrue(self.client.login(username=login, password=password))
        self.client.login(username="boss", password="Admin12345!")

        r = self.post("faculty_account", self.fac.pk)
        self.assertContains(r, "dekan.")
        self.assertTrue(User.objects.filter(role="dean", managed_faculty=self.fac).exists())

        r = self.post("tutors_bulk")  # qolgan tyutorlar -> Excel
        self.assertEqual(r["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertFalse(Tutor.objects.filter(is_active=True, user__isnull=True).exists())
        r = self.post("deans_bulk")
        self.assertIn("spreadsheetml", r["Content-Type"])

        r = self.post("user_password", self.user.pk)
        new = r.content.decode().split('class="pwd">')[1].split("<")[0]
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new))
        self.assertTrue(self.user.must_change_password)
        self.assertEqual(self.post("user_password", self.admin.pk).status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("Admin12345!"))
