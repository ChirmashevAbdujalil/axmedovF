"""Rollar, tyutor tasdiqlashi, tekshirish kodi va ochiq tekshirish sahifasi."""
import io
import re
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from docx import Document
from openpyxl import load_workbook

from accounts.models import User
from accounts.staff import credentials_xlsx, ensure_dean_account, ensure_tutor_account
from reports.docgen import build_docx
from reports.models import Entry
from reports.pdfgen import build_pdf_direct
from stats.services import build_stats, resolve_scope
from tests import test_platform as tp

P = tp.PlatformTests


def footer_text(section):
    f = section.footer
    parts = [p.text for p in f.paragraphs]
    parts += [c.text for t in f.tables for row in t.rows for c in row.cells]
    return " ".join(parts)


@override_settings(MEDIA_ROOT=tp.MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot",
                   TELEGRAM_RECHECK_SECONDS=0, SITE_URL="https://ijtimoiyfaollik.uz")
class ReviewTests(TestCase):
    setUp_base = P.setUp
    link_via_bot = P.link_via_bot
    subscribe = P.subscribe
    entry_data = P.entry_data

    def setUp(self):
        self.setUp_base()
        cache.clear()
        cred = ensure_tutor_account(self.tutor)
        self.tutor_user = User.objects.get(username=cred.username)
        self.tutor_user.must_change_password = False
        self.tutor_user.save()
        self.tutor_password = cred.password
        self.e1 = self.make("Kitob kechasi")
        self.e2 = self.make("Yosh kitobxon")

    def make(self, title, user=None):
        e = Entry.objects.create(user=user or self.user, year=self.year, direction=self.dir, title=title,
                                 summary="Matn", event_name="Tadbir", event_place="Zal", role="Tashkilotchi")
        e.move_to_end()
        e.save()
        return e

    def open_review(self, start_delta=-1, end_delta=None):
        now = timezone.now()
        self.year.review_starts_at = now + timedelta(hours=start_delta)
        self.year.review_ends_at = now + timedelta(hours=end_delta) if end_delta is not None else None
        self.year.save()

    def as_tutor(self):
        self.client.force_login(self.tutor_user)

    def decide(self, entry, action, comment=""):
        return self.client.post(reverse("review:decide", args=[entry.pk]), {"action": action, "comment": comment})

    # ------------------------------------------------------------ hisoblar
    def test_staff_accounts_and_credentials_file(self):
        self.assertEqual(self.tutor_user.role, User.Role.TUTOR)
        self.assertTrue(self.tutor_user.is_tutor)
        self.assertTrue(self.tutor_user.username.startswith("norboyev"))
        self.assertIsNone(ensure_tutor_account(self.tutor))  # qayta — yangi parol yaratilmaydi
        dean = ensure_dean_account(self.fac)
        u = User.objects.get(username=dean.username)
        self.assertTrue(u.is_dean and u.must_change_password)
        self.assertEqual(u.managed_faculty, self.fac)
        self.assertTrue(re.search(r"\d", dean.password) and len(dean.password) == 10)
        wb = load_workbook(io.BytesIO(credentials_xlsx([dean], "https://ijtimoiyfaollik.uz/accounts/login/")))
        rows = [[c.value for c in r] for r in wb.active.iter_rows(min_row=6)]
        self.assertEqual(rows[0][5:7], [dean.username, dean.password])
        # staff hisoblar statistikada talaba sifatida sanalmaydi
        admin = User.objects.create_superuser("root", password="x")
        self.assertEqual(build_stats(resolve_scope(admin, {})).kpi["students"], 1)

    def test_admin_action_creates_tutor_logins(self):
        admin = User.objects.create_superuser("root", password="x")
        self.client.force_login(admin)
        r = self.client.post(reverse("admin:accounts_tutor_changelist"),
                             {"action": "tutor_accounts_create", "_selected_action": [self.other_tutor.pk]})
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])
        self.other_tutor.refresh_from_db()
        self.assertIsNotNone(self.other_tutor.user)

    def test_first_login_forces_password_change(self):
        self.tutor_user.must_change_password = True
        self.tutor_user.save()
        self.client.login(username=self.tutor_user.username, password=self.tutor_password)
        r = self.client.get(reverse("review:home"))
        self.assertRedirects(r, reverse("accounts:change_password"))
        r = self.client.post(reverse("accounts:change_password"), {
            "old_password": self.tutor_password, "new_password1": "Yangi!Parol2027", "new_password2": "Yangi!Parol2027"})
        self.assertRedirects(r, reverse("core:dashboard"), target_status_code=302)
        self.tutor_user.refresh_from_db()
        self.assertFalse(self.tutor_user.must_change_password)
        self.assertEqual(self.client.get(reverse("review:home")).status_code, 200)
        # kabinet tyutorni o'z paneliga yo'naltiradi
        self.assertRedirects(self.client.get(reverse("core:dashboard")), reverse("review:home"))

    # ------------------------------------------------------------ muddat
    def test_hidden_and_locked_before_start(self):
        self.open_review(start_delta=+24)  # ertaga boshlanadi
        self.as_tutor()
        r = self.client.get(reverse("review:student", args=[self.user.pk]))
        self.assertContains(r, "Tasdiqlash")
        self.assertNotContains(r, 'name="action" value="approve"')
        self.decide(self.e1, "approve")
        self.e1.refresh_from_db()
        self.assertEqual(self.e1.status, Entry.Status.PENDING)
        # talabaga hech narsa ko'rinmaydi: na status, na hujjatda belgi
        self.subscribe()
        r = self.client.get(reverse("reports:direction", args=[self.year.pk, self.dir.pk]))
        self.assertNotContains(r, "Tyutor tekshiruvida")
        doc = Document(io.BytesIO(build_docx(Entry.objects.all())))
        self.assertTrue(all("TASDIQ" not in footer_text(s) for s in doc.sections))

    def test_closed_after_end(self):
        self.open_review(start_delta=-48, end_delta=-1)
        self.as_tutor()
        self.decide(self.e1, "approve")
        self.e1.refresh_from_db()
        self.assertEqual(self.e1.status, Entry.Status.PENDING)

    # ------------------------------------------------------------ tasdiqlash
    def test_approve_reject_flow_and_documents(self):
        self.open_review()
        self.link_via_bot()  # talaba botga ulangan — xabar Telegram'ga boradi
        self.as_tutor()
        r = self.decide(self.e2, "reject")  # izohsiz rad etib bo'lmaydi
        self.e2.refresh_from_db()
        self.assertEqual(self.e2.status, Entry.Status.PENDING)
        with self.captureOnCommitCallbacks(execute=True):
            self.decide(self.e2, "reject", "2-rasm tadbirga tegishli emas")
            self.decide(self.e1, "approve")
        self.e1.refresh_from_db()
        self.e2.refresh_from_db()
        code = self.e1.verify_code
        self.assertRegex(code, r"^[A-Z2-9]{6}$")
        self.assertTrue(any(c.isdigit() for c in code) and any(c.isalpha() for c in code))
        self.assertEqual(self.e2.status, Entry.Status.REJECTED)
        self.assertIsNone(self.e2.verify_code)
        # Telegram xabarlari
        texts = [m["text"] for m in self.tg.sent]
        self.assertTrue(any(code in t for t in texts))
        self.assertTrue(any("2-rasm tadbirga tegishli emas" in t for t in texts))

        # Word: 1-sahifa — kod va manzil, 2-sahifa — TASDIQLANMAGAN
        qs = Entry.objects.filter(user=self.user).select_related("year", "reviewed_by", "direction", "user")
        doc = Document(io.BytesIO(build_docx(qs)))
        self.assertIn(code, footer_text(doc.sections[0]))
        self.assertIn("https://ijtimoiyfaollik.uz/tekshirish/", footer_text(doc.sections[0]))
        self.assertIn("TASDIQLANMAGAN", footer_text(doc.sections[1]))
        self.assertNotIn(code, footer_text(doc.sections[1]))
        self.assertTrue(build_pdf_direct(qs).startswith(b"%PDF"))

        # Talaba: status, kod va izoh ko'rinadi; brauzerdagi ko'rinishda belgi
        self.subscribe()
        r = self.client.get(reverse("reports:direction", args=[self.year.pk, self.dir.pk]))
        self.assertContains(r, code)
        self.assertContains(r, "2-rasm tadbirga tegishli emas")
        r = self.client.get(reverse("reports:preview", args=[self.year.pk, self.dir.pk]))
        self.assertContains(r, code)
        self.assertContains(r, "TASDIQLANMAGAN")

        # Ochiq tekshirish sahifasi (login shart emas)
        self.client.logout()
        r = self.client.get(reverse("review:verify_code", args=[code.lower()]))
        self.assertContains(r, "Hujjat tasdiqlangan")
        self.assertContains(r, "Yusupov Bobur")
        self.assertContains(r, "Kitob kechasi")
        r = self.client.get(reverse("review:verify"), {"kod": code})
        self.assertRedirects(r, reverse("review:verify_code", args=[code]))
        r = self.client.get(reverse("review:verify_code", args=["ZZZZ22"]))
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "topilmadi", status_code=404)

    def test_editing_approved_page_revokes_code(self):
        self.open_review()
        self.as_tutor()
        self.decide(self.e1, "approve")
        self.e1.refresh_from_db()
        code = self.e1.verify_code
        self.subscribe()
        r = self.client.post(reverse("reports:edit", args=[self.e1.pk]), self.entry_data(title="Boshqa sarlavha"))
        self.assertEqual(r.status_code, 302)
        self.e1.refresh_from_db()
        self.assertEqual(self.e1.status, Entry.Status.PENDING)
        self.assertIsNone(self.e1.verify_code)
        self.assertEqual(self.client.get(reverse("review:verify_code", args=[code])).status_code, 404)

    def test_duplicate_of_approved_page_is_pending(self):
        self.open_review()
        self.as_tutor()
        self.decide(self.e1, "approve")
        self.subscribe()
        self.client.post(reverse("reports:duplicate", args=[self.e1.pk]))
        copy = Entry.objects.get(title__endswith="(nusxa)")
        self.assertEqual(copy.status, Entry.Status.PENDING)
        self.assertIsNone(copy.verify_code)

    def test_approve_all(self):
        self.open_review()
        self.as_tutor()
        r = self.client.post(reverse("review:approve_all", args=[self.user.pk]), {"year": self.year.pk})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Entry.objects.filter(status=Entry.Status.APPROVED).count(), 2)
        self.assertEqual(len(set(Entry.objects.values_list("verify_code", flat=True))), 2)

    # ------------------------------------------------------------ ruxsatlar
    def test_permissions(self):
        self.open_review()
        # boshqa fakultet tyutori bu talabani ko'rmaydi
        cred = ensure_tutor_account(self.other_tutor)
        other = User.objects.get(username=cred.username)
        other.must_change_password = False
        other.save()
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("review:student", args=[self.user.pk])).status_code, 404)
        self.assertEqual(self.decide(self.e1, "approve").status_code, 404)
        # dekan o'z fakultetini ko'radi, lekin tasdiqlamaydi
        dean = User.objects.get(username=ensure_dean_account(self.fac).username)
        dean.must_change_password = False
        dean.save()
        self.client.force_login(dean)
        r = self.client.get(reverse("review:home"))
        self.assertContains(r, "Yusupov")
        r = self.client.get(reverse("review:student", args=[self.user.pk]))
        self.assertContains(r, "Kitob kechasi")
        self.assertNotContains(r, 'name="action" value="approve"')
        self.assertEqual(self.decide(self.e1, "approve").status_code, 403)
        r = self.client.get(reverse("review:download", args=[self.user.pk, "docx"]))
        self.assertEqual(r.status_code, 200)
        # boshqa fakultet dekani ko'rmaydi
        dean2 = User.objects.get(username=ensure_dean_account(self.other_fac).username)
        dean2.must_change_password = False
        dean2.save()
        self.client.force_login(dean2)
        self.assertEqual(self.client.get(reverse("review:student", args=[self.user.pk])).status_code, 404)
        # talaba panelga kira olmaydi
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("review:home")).status_code, 403)

    def test_verify_rate_limit(self):
        for _ in range(30):
            self.client.get(reverse("review:verify_code", args=["AAAA22"]))
        self.assertEqual(self.client.get(reverse("review:verify_code", args=["AAAA22"])).status_code, 429)

    @override_settings(DEBUG=True)
    def test_demo_accounts_command(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        out = io.StringIO()
        call_command("demo_accounts", "--start-review", stdout=out)
        self.assertIn("demo.tyutor", out.getvalue())
        call_command("demo_accounts", stdout=io.StringIO())  # qayta ishga tushirish xavfsiz
        self.assertEqual(User.objects.filter(username__startswith="demo.").count(), 5)
        tutor = User.objects.get(username="demo.tyutor")
        self.assertTrue(tutor.is_tutor)
        self.assertFalse(tutor.tutor_profile.is_active)  # ro'yxatda chiqmaydi
        self.assertTrue(User.objects.get(username="demo.dekan").is_dean)
        s1 = User.objects.get(username="demo.talaba1")
        self.assertEqual(s1.entries.count(), 3)
        self.assertEqual(s1.tutor, tutor.tutor_profile)
        self.assertTrue(self.client.login(username="demo.tyutor", password="Demo12345!"))
        self.assertContains(self.client.get(reverse("review:home")), "Karimov")
        self.client.login(username="demo.talaba1", password="Demo12345!")
        self.assertEqual(self.client.get(reverse("reports:index")).status_code, 200)
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("demo_accounts", stdout=io.StringIO())
        call_command("demo_accounts", "--delete", stdout=io.StringIO())
        self.assertFalse(User.objects.filter(username__startswith="demo.").exists())
        self.assertFalse(Entry.objects.filter(user=s1).exists())
