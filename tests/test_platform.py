"""Platformaning asosiy jarayonlari uchun testlar: python manage.py test"""
import io
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from docx import Document
from PIL import Image

from accounts.models import Faculty, Tutor, User
from reports.docgen import build_docx
from reports.models import AcademicYear, Direction, Entry
from tg.bot import handle_update
from tg.models import Channel, TelegramLink
from tg.services import subscription_state

MEDIA = tempfile.mkdtemp()


def png(name="a.png", size=(800, 600)):
    buf = io.BytesIO()
    Image.new("RGB", size, (80, 120, 200)).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class FakeTelegram:
    """Telegram Bot API o'rnini bosuvchi soxta obyekt."""

    def __init__(self):
        self.members = {}  # (chat_id, user_id) -> status
        self.sent = []

    def __call__(self, method, **p):
        if method == "getChatMember":
            return {"status": self.members.get((p["chat_id"], p["user_id"]), "left")}
        if method == "sendMessage":
            self.sent.append(p)
        return {}


@override_settings(MEDIA_ROOT=MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot", TELEGRAM_RECHECK_SECONDS=0)
class PlatformTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.fac = Faculty.objects.create(name="Iqtisodiyot", dean_name="S.Ahmadjonov", deputy_dean_name="G.Yusupova")
        self.other_fac = Faculty.objects.create(name="Energetika")
        self.tutor = Tutor.objects.create(faculty=self.fac, last_name="Norboyev", first_name="Akmal")
        self.other_tutor = Tutor.objects.create(faculty=self.other_fac, last_name="Tursunov", first_name="Jasur")
        self.year = AcademicYear.objects.create(name="2026-2027", is_default=True)
        self.dir = Direction.objects.create(name="Kitobxonlik madaniyati")
        self.ch = Channel.objects.create(title="Rasmiy kanal", chat_id="@rasmiy", url="https://t.me/rasmiy")
        self.user = User.objects.create_user(
            "bobur", password="Test12345!", first_name="Bobur", last_name="Yusupov",
            phone="+998901234567", faculty=self.fac, tutor=self.tutor, course="2",
        )
        self.tg = FakeTelegram()
        p1 = mock.patch("tg.services.api", self.tg)
        p2 = mock.patch("tg.bot.api", self.tg)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)

    def register_data(self, **kw):
        data = {
            "username": "sardor", "last_name": "Karimov", "first_name": "Sardor", "phone": "+998 90 111 22 33",
            "faculty": self.fac.pk, "tutor": self.tutor.pk, "course": "M",
            "password1": "Qwerty!2345", "password2": "Qwerty!2345",
        }
        data.update(kw)
        return data

    # ---------------------------------------------------------- ro'yxatdan o'tish
    def test_register_ok(self):
        r = self.client.post(reverse("accounts:register"), self.register_data())
        self.assertRedirects(r, reverse("core:dashboard"))
        u = User.objects.get(username="sardor")
        self.assertEqual(u.phone, "+998901112233")
        self.assertEqual(u.course, "M")

    def test_register_rejects_tutor_from_other_faculty(self):
        r = self.client.post(reverse("accounts:register"), self.register_data(tutor=self.other_tutor.pk))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="sardor").exists())

    # ------------------------------------------------------------- telegram
    def link_via_bot(self, tg_id=555):
        link = TelegramLink.objects.get_or_create(user=self.user)[0]
        handle_update({"message": {"text": f"/start {link.token}", "from": {"id": tg_id, "first_name": "B"}, "chat": {"id": tg_id, "type": "private"}}})
        link.refresh_from_db()
        return link

    def test_gate_blocks_until_subscribed_and_data_survives_leaving(self):
        self.client.login(username="bobur", password="Test12345!")
        # 1) bog'lanmagan -> bo'lim yopiq
        r = self.client.get(reverse("reports:index"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("tg:gate"), r["Location"])

        # 2) botga /start -> bog'landi, lekin kanalga a'zo emas
        link = self.link_via_bot()
        self.assertEqual(link.telegram_id, 555)
        self.assertFalse(subscription_state(self.user)["allowed"])

        # 3) kanalga a'zo bo'ldi -> ochiq
        self.tg.members[("@rasmiy", 555)] = "member"
        self.assertTrue(subscription_state(self.user)["allowed"])
        self.assertEqual(self.client.get(reverse("reports:index")).status_code, 200)
        Entry.objects.create(user=self.user, year=self.year, direction=self.dir, title="T", summary="S",
                             event_name="E", event_place="P", role="R")

        # 4) kanaldan chiqdi -> yopiq, sababi "left", ma'lumotlar o'chmagan
        self.tg.members[("@rasmiy", 555)] = "left"
        state = subscription_state(self.user)
        self.assertFalse(state["allowed"])
        self.assertEqual(state["reason"], "left")
        r = self.client.get(reverse("tg:gate"))
        self.assertContains(r, "chiqib ketgansiz")
        self.assertEqual(Entry.objects.filter(user=self.user).count(), 1)

        # 5) qayta a'zo bo'ldi -> yana ochiq
        self.tg.members[("@rasmiy", 555)] = "administrator"
        self.assertTrue(subscription_state(self.user)["allowed"])

    def test_one_telegram_one_account(self):
        self.link_via_bot(777)
        other = User.objects.create_user("x", password="Test12345!")
        link2 = TelegramLink.objects.create(user=other)
        handle_update({"message": {"text": f"/start {link2.token}", "from": {"id": 777}, "chat": {"id": 777, "type": "private"}}})
        link2.refresh_from_db()
        self.assertIsNone(link2.telegram_id)

    def test_token_is_one_time(self):
        link = TelegramLink.objects.create(user=self.user)
        old = link.token
        self.link_via_bot()
        link.refresh_from_db()
        self.assertNotEqual(link.token, old)

    def test_recheck_cache(self):
        link = self.link_via_bot()
        self.tg.members[("@rasmiy", 555)] = "member"
        with override_settings(TELEGRAM_RECHECK_SECONDS=3600):
            self.assertTrue(subscription_state(self.user, force=True)["allowed"])
            self.tg.members[("@rasmiy", 555)] = "left"
            self.assertTrue(subscription_state(self.user)["allowed"])  # kesh
            link.checked_at = timezone.now() - timedelta(hours=2)
            link.save()
            self.assertFalse(subscription_state(self.user)["allowed"])  # muddat o'tdi

    # -------------------------------------------------------------- hujjatlar
    def subscribe(self):
        self.link_via_bot()
        self.tg.members[("@rasmiy", 555)] = "member"
        self.client.login(username="bobur", password="Test12345!")

    def entry_data(self, **kw):
        d = {"year": self.year.pk, "direction": self.dir.pk, "title": "Sarlavha", "summary": "Matn " * 50,
             "event_name": "Tadbir", "event_place": "Joy", "role": "Tashkilotchi", "link": "https://t.me/a/1"}
        d.update(kw)
        return d

    def test_create_entry_with_images(self):
        self.subscribe()
        r = self.client.post(reverse("reports:create"), {**self.entry_data(), "images": [png(), png("b.png")]})
        self.assertEqual(r.status_code, 302)
        e = Entry.objects.get()
        self.assertEqual(e.images.count(), 2)

    def test_summary_word_limit(self):
        self.subscribe()
        r = self.client.post(reverse("reports:create"), self.entry_data(summary="so‘z " * 201))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Entry.objects.count(), 0)

    def test_max_six_images(self):
        self.subscribe()
        r = self.client.post(reverse("reports:create"), {**self.entry_data(), "images": [png(f"{i}.png") for i in range(7)]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Entry.objects.count(), 0)

    def test_cannot_touch_others_entry(self):
        other = User.objects.create_user("x", password="Test12345!")
        e = Entry.objects.create(user=other, year=self.year, direction=self.dir, title="T", summary="S",
                                 event_name="E", event_place="P", role="R")
        self.subscribe()
        self.assertEqual(self.client.get(reverse("reports:edit", args=[e.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reports:delete", args=[e.pk])).status_code, 404)

    def test_download_docx(self):
        self.subscribe()
        for i in range(3):
            Entry.objects.create(user=self.user, year=self.year, direction=self.dir, title=f"T{i}", summary="S",
                                 event_name="E", event_place="P", role="R")
        r = self.client.get(reverse("reports:download", args=[self.year.pk, self.dir.pk, "docx"]))
        self.assertEqual(r.status_code, 200)
        doc = Document(io.BytesIO(r.content))
        xml = doc.element.xml
        self.assertEqual(xml.count('w:type="page"'), 2)  # 3 sahifa = 2 ta sahifa uzilishi
        self.assertEqual(doc.tables[0].rows[0].cells[1].text, "Kitobxonlik madaniyati")
        texts = " ".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        for sig in ("S.Ahmadjonov", "G.Yusupova", "A.Norboyev", "B.Yusupov"):
            self.assertIn(sig, texts)

    def test_build_docx_empty(self):
        self.assertTrue(build_docx([]).startswith(b"PK"))

    def test_student_can_override_signatures(self):
        self.client.login(username="bobur", password="Test12345!")
        data = {
            "last_name": "Yusupov", "first_name": "Bobur", "phone": "+998901234567", "faculty": self.fac.pk,
            "tutor": self.tutor.pk, "course": "2", "group": "",
            "sig_dean": " A.Valiyev ", "sig_deputy": "", "sig_tutor": "N.Komilova", "sig_student": "",
        }
        r = self.client.post(reverse("accounts:profile"), data)
        self.assertEqual(r.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.dean_signature, "A.Valiyev")      # talaba kiritgani
        self.assertEqual(self.user.deputy_signature, "G.Yusupova")   # bo'sh -> avtomatik
        self.assertEqual(self.user.tutor_signature, "N.Komilova")
        self.assertEqual(self.user.student_signature, "B.Yusupov")
        Entry.objects.create(user=self.user, year=self.year, direction=self.dir, title="T", summary="S",
                             event_name="E", event_place="P", role="R")
        doc = Document(io.BytesIO(build_docx(Entry.objects.select_related("user"))))
        texts = " ".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        self.assertIn("A.Valiyev", texts)
        self.assertNotIn("S.Ahmadjonov", texts)
        self.assertIn("N.Komilova", texts)
