"""Statistika: har bir rol faqat o'ziga tegishli doirani ko'radi; yangi ko'rsatkichlar."""
import io

from django.test import override_settings
from django.urls import reverse
from openpyxl import load_workbook

from accounts.models import Tutor, User
from accounts.staff import ensure_dean_account, ensure_tutor_account
from reports.models import Entry
from stats.services import build_stats, resolve_scope
from tests import test_platform as tp


@override_settings(MEDIA_ROOT=tp.MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot", TELEGRAM_RECHECK_SECONDS=0)
class StatsRoleTests(tp.TestCase):
    setUp_base = tp.PlatformTests.setUp

    def setUp(self):
        self.setUp_base()
        # Iqtisodiyot: Norboyev (bobur + aziz), Qodirova (dilnoza); Energetika: Tursunov (jasur)
        self.tutor2 = Tutor.objects.create(faculty=self.fac, last_name="Qodirova", first_name="Malika")
        self.aziz = self.student("aziz", self.fac, self.tutor, group="21-24")
        self.dilnoza = self.student("dilnoza", self.fac, self.tutor2, group="22-24")
        self.jasur = self.student("jasur", self.other_fac, self.other_tutor)
        self.user.group = "21-24"
        self.user.save()
        self.page(self.user, 3)
        self.page(self.aziz, 1, status=Entry.Status.REJECTED)
        self.page(self.dilnoza, 2, status=Entry.Status.APPROVED)
        self.page(self.jasur, 4)

    def student(self, username, faculty, tutor, group=""):
        return User.objects.create_user(username, password="x", first_name=username.title(), last_name="T",
                                        faculty=faculty, tutor=tutor, course="1", group=group)

    def page(self, user, n, status=Entry.Status.PENDING):
        for i in range(n):
            Entry.objects.create(user=user, year=self.year, direction=self.dir, title=f"T{i}", summary="S",
                                 event_name="E", event_place="P", role="R", status=status)

    def login_tutor(self, tutor):
        cred = ensure_tutor_account(tutor)
        u = User.objects.get(username=cred.username)
        u.must_change_password = False
        u.save()
        self.client.force_login(u)
        return u

    def names(self, r):
        return {s["username"] for s in r.context["st"].students}

    # ------------------------------------------------------------------
    def test_tutor_sees_only_own_students(self):
        self.login_tutor(self.tutor)
        url = reverse("stats:index")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.names(r), {"bobur", "aziz"})
        self.assertContains(r, "sizga biriktirilgan talabalar")
        self.assertEqual(r.context["st"].kpi["pages"], 4)
        self.assertEqual(r.context["scope"].dimension, "group")
        # boshqa tyutor yoki fakultetni so'rasa ham — faqat o'zi
        for params in ({"tutor": self.tutor2.pk}, {"faculty": self.other_fac.pk}, {"tutor": self.other_tutor.pk}):
            self.assertEqual(self.names(self.client.get(url, params)), {"bobur", "aziz"}, params)
        # guruh bo'yicha toraytirish
        self.assertEqual(self.names(self.client.get(url, {"group": "21-24"})), {"bobur", "aziz"})
        # Excel ham faqat o'z talabalari
        wb = load_workbook(io.BytesIO(self.client.get(reverse("stats:export"), {"faculty": self.other_fac.pk}).content))
        logins = {row[2].value for row in wb["Talabalar"].iter_rows(min_row=2)}
        self.assertEqual(logins, {"bobur", "aziz"})
        self.assertIn("Guruh×yo‘nalish", wb.sheetnames)
        # menyuda statistika havolasi bor
        self.assertContains(self.client.get(reverse("review:home")), reverse("stats:index"))

    def test_dean_sees_own_faculty_and_can_drill_to_tutor(self):
        cred = ensure_dean_account(self.fac)
        dean = User.objects.get(username=cred.username)
        dean.must_change_password = False
        dean.save()
        self.client.force_login(dean)
        url = reverse("stats:index")
        r = self.client.get(url, {"faculty": self.other_fac.pk})
        self.assertEqual(self.names(r), {"bobur", "aziz", "dilnoza"})
        self.assertEqual(r.context["scope"].dimension, "tutor")
        segs = {s["name"]: s for s in r.context["st"].segments}
        self.assertEqual(segs["Norboyev Akmal"]["pages"], 4)
        self.assertEqual(segs["Qodirova Malika"]["approved"], 2)
        self.assertIn(f"tutor={self.tutor2.pk}", segs["Qodirova Malika"]["link"])
        # o'z fakultetidagi tyutorni tanlash mumkin, boshqa fakultetnikini — yo'q
        self.assertEqual(self.names(self.client.get(url, {"tutor": self.tutor2.pk})), {"dilnoza"})
        self.assertEqual(self.names(self.client.get(url, {"tutor": self.other_tutor.pk})), {"bobur", "aziz", "dilnoza"})

    def test_admin_scope_and_new_metrics(self):
        admin = User.objects.create_superuser("root", password="x")
        st = build_stats(resolve_scope(admin, {}))
        k = st.kpi
        self.assertEqual(k["students"], 4)
        self.assertEqual((k["pages"], k["approved"], k["pending"], k["rejected"]), (10, 2, 7, 1))
        self.assertEqual(k["with_rejected"], 1)
        self.assertEqual(k["reviewed_pct"], 30)
        self.assertEqual(st.scope.dimension, "faculty")
        self.assertEqual(sum(b["v"] for b in st.buckets), 4)
        self.assertEqual(sum(st.timeline["series"][0]["bars"][i]["v"] for i in range(st.timeline["weeks"])), 10)
        self.assertEqual([c["name"] for c in st.courses], ["1-bosqich"] if not self.user.course == "2"
                         else ["1-bosqich", "2-bosqich"])
        # fakultet -> tyutor -> guruh
        st = build_stats(resolve_scope(admin, {"faculty": self.fac.pk, "tutor": self.tutor.pk}))
        self.assertEqual(st.scope.dimension, "group")
        self.assertEqual(st.kpi["students"], 2)
        self.client.force_login(admin)
        r = self.client.get(reverse("stats:index"), {"faculty": self.fac.pk})
        self.assertContains(r, "Tyutorlar kesimida")
        self.assertContains(r, "Haftalik dinamika")
        self.assertContains(r, "E’tibor talab qiladi")

    def test_student_has_no_access(self):
        self.client.login(username="bobur", password="Test12345!")
        self.assertEqual(self.client.get(reverse("stats:index")).status_code, 403)

    def test_tutor_dashboard_has_own_stats_section(self):
        self.login_tutor(self.tutor)
        r = self.client.get(reverse("review:home"))
        self.assertEqual(r.status_code, 200)
        st = r.context["st"]
        self.assertIsNotNone(st)
        self.assertEqual(self.names(r), {"bobur", "aziz"})
        self.assertEqual(st.kpi["with_rejected"], 1)
        self.assertEqual(st.kpi["with_pending"], 1)
        self.assertContains(r, "📊 Statistikam")
        self.assertContains(r, "holat=rejected#talabalar")
        self.assertContains(r, 'id="chart-tip"')
        self.assertEqual({s["name"] for s in st.segments}, {"21-24"})
        # boshqa tyutor/fakultet parametrlari statistikani kengaytirmaydi
        r = self.client.get(reverse("review:home"), {"tutor": self.tutor2.pk, "faculty": self.other_fac.pk})
        self.assertEqual(self.names(r), {"bobur", "aziz"})

    def test_dean_dashboard_unchanged(self):
        cred = ensure_dean_account(self.fac)
        dean = User.objects.get(username=cred.username)
        dean.must_change_password = False
        dean.save()
        self.client.force_login(dean)
        r = self.client.get(reverse("review:home"))
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.context["st"])
        self.assertNotContains(r, "📊 Statistikam")
