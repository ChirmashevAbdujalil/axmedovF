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
from tg.services import TelegramError, subscription_state

MEDIA = tempfile.mkdtemp()


def png(name="a.png", size=(800, 600)):
    buf = io.BytesIO()
    Image.new("RGB", size, (80, 120, 200)).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class FakeTelegram:
    """Telegram Bot API o'rnini bosuvchi soxta obyekt."""

    def __init__(self):
        self.members = {}  # (chat_id, user_id) -> status
        self.errors = {}  # chat_id -> getChatMember xato matni
        self.sent = []
        self.edited = []
        self.answers = []

    def __call__(self, method, **p):
        if method == "getChatMember":
            if p["chat_id"] in self.errors:
                raise TelegramError(self.errors[p["chat_id"]])
            return {"status": self.members.get((p["chat_id"], p["user_id"]), "left")}
        if method == "sendMessage":
            self.sent.append(p)
        if method == "editMessageText":
            self.edited.append(p)
        if method == "answerCallbackQuery":
            self.answers.append(p)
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

    def test_misconfigured_channel_does_not_block_and_list_is_never_empty(self):
        link = self.link_via_bot()
        # Bot ikkinchi kanalda admin emas -> u kanal talabani to'smaydi
        Channel.objects.create(title="Bot admin emas", chat_id="@noadmin", url="https://t.me/noadmin")
        self.tg.errors["@noadmin"] = "Bad Request: member list is inaccessible"
        self.assertFalse(subscription_state(self.user, force=True)["allowed"])
        last = self.tg.sent[-1]
        self.assertIn("Rasmiy kanal", last["text"])  # kanal nomi ro'yxatda ko'rinadi
        self.tg.members[("@rasmiy", 555)] = "member"
        self.assertTrue(subscription_state(self.user, force=True)["allowed"])

        # Aloqa yo'q -> bo'sh ro'yxat emas, "qayta bosing" xabari; tugma bosilganda xabar tahrirlanadi
        link.is_subscribed = False
        link.missing_channels = []
        link.save()
        self.tg.errors["@rasmiy"] = "Read timed out"
        handle_update({"callback_query": {"id": "q1", "from": {"id": 555}, "message": {"message_id": 42}, "data": "check"}})
        self.assertEqual(self.tg.edited[-1]["message_id"], 42)
        self.assertIn("aloqa bo‘lmadi", self.tg.edited[-1]["text"])
        self.assertTrue(self.tg.answers)

    def test_check_button_edits_message_and_confirms(self):
        self.link_via_bot()
        n_sent = len(self.tg.sent)
        self.tg.members[("@rasmiy", 555)] = "member"
        handle_update({"callback_query": {"id": "q2", "from": {"id": 555}, "message": {"message_id": 7}, "data": "check"}})
        self.assertEqual(len(self.tg.sent), n_sent)  # yangi xabar emas, tahrir
        self.assertIn("Tasdiqlandi", self.tg.edited[-1]["text"])
        self.assertIn("Tasdiqlandi", self.tg.answers[-1]["text"])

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
        self.assertEqual(len(doc.sections), 3)  # har bir tadbir — yangi sahifadan boshlanadigan alohida bo'lim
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


@override_settings(MEDIA_ROOT=MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot",
                   TELEGRAM_WEBHOOK_SECRET="s3cret", SITE_URL="https://ijtimoiyfaollik.uz")
class HostingTests(TestCase):
    """Hostingga joylash: webhook (bot sayt ichida), PDF zaxira generatori, bot holati sahifasi."""

    def setUp(self):
        self.tg = FakeTelegram()
        self.calls = []
        orig = self.tg.__call__

        def fake(method, **p):
            self.calls.append(method)
            if method == "getMe":
                return {"id": 1, "username": "test_bot"}
            if method == "getWebhookInfo":
                return {"url": "", "pending_update_count": 0}
            return orig(method, **p)

        for target in ("tg.services.api", "tg.bot.api", "tg.views.api"):
            pt = mock.patch(target, fake)
            pt.start()
            self.addCleanup(pt.stop)

    def test_webhook_mode_auto(self):
        from tg.services import webhook_enabled, webhook_url

        self.assertTrue(webhook_enabled())
        self.assertEqual(webhook_url(), "https://ijtimoiyfaollik.uz/telegram/webhook/s3cret/")
        with override_settings(SITE_URL="http://127.0.0.1:8000"):
            self.assertFalse(webhook_enabled())
        with override_settings(TELEGRAM_MODE="polling"):
            self.assertFalse(webhook_enabled())

    def test_ensure_webhook_sets_when_missing(self):
        from tg.services import ensure_webhook

        ensure_webhook()
        self.assertIn("setWebhook", self.calls)

    def test_webhook_endpoint_requires_secret(self):
        url = reverse("tg:webhook", args=["s3cret"])
        body = '{"update_id": 1}'
        r = self.client.post(url, body, content_type="application/json")
        self.assertEqual(r.status_code, 403)  # sarlavhasiz
        r = self.client.post(url, body, content_type="application/json",
                             HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="s3cret")
        self.assertEqual(r.status_code, 200)

    def test_setup_page_staff_only(self):
        u = User.objects.create_user("st", password="Test12345!", is_staff=True)
        self.client.login(username="st", password="Test12345!")
        r = self.client.get(reverse("tg:setup"))
        self.assertContains(r, "@test_bot")
        self.client.post(reverse("tg:setup"), {"action": "set"})
        self.assertIn("setWebhook", self.calls)
        u.is_staff = False
        u.save()
        self.assertEqual(self.client.get(reverse("tg:setup")).status_code, 302)

    def test_pdf_without_libreoffice(self):
        from reports.pdfgen import build_pdf

        fac = Faculty.objects.create(name="F", dean_name="S.Ahmadjonov")
        user = User.objects.create_user("p", password="x", first_name="Bobur", last_name="Yusupov", faculty=fac)
        y = AcademicYear.objects.create(name="2026-2027")
        d = Direction.objects.create(name="Kitobxonlik madaniyati")
        e = Entry.objects.create(user=user, year=y, direction=d, title="Sarlavha “qo‘shtirnoq”", summary="Matn <b>&",
                                 event_name="E", event_place="P", role="R", link="https://t.me/a/1")
        with mock.patch("reports.docgen.find_soffice", return_value=None):
            data = build_pdf([e])
        self.assertTrue(data.startswith(b"%PDF"))

    def test_bootstrap_auto_setup(self):
        from config import bootstrap

        with override_settings(AUTO_MIGRATE=True, ADMIN_USERNAME="boss", ADMIN_PASSWORD="Boss12345!"):
            bootstrap._auto_setup()
        self.assertTrue(User.objects.filter(username="boss", is_superuser=True).exists())
        self.assertTrue(Faculty.objects.exists())
