"""Yangi imkoniyatlar: tartiblash/nusxa, brauzerda ko'rish, dekanat statistikasi, PWA."""
import io
import json

from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from accounts.models import Faculty, User
from reports.models import Direction, Entry
from stats.services import build_stats, resolve_scope
from tests import test_platform as tp

P = tp.PlatformTests


@override_settings(MEDIA_ROOT=tp.MEDIA, TELEGRAM_BOT_TOKEN="x", TELEGRAM_BOT_USERNAME="test_bot", TELEGRAM_RECHECK_SECONDS=0)
class FeatureTests(TestCase):
    setUp = P.setUp
    link_via_bot = P.link_via_bot
    subscribe = P.subscribe
    entry_data = P.entry_data

    def make(self, n, user=None, direction=None):
        out = []
        for i in range(n):
            e = Entry.objects.create(user=user or self.user, year=self.year, direction=direction or self.dir,
                                     title=f"T{i}", summary="S", event_name="E", event_place="P", role="R")
            e.move_to_end()
            out.append(e)
        return out

    # ------------------------------------------------------------ tartiblash
    def test_new_entries_go_to_end(self):
        self.subscribe()
        self.client.post(reverse("reports:create"), self.entry_data(title="Birinchi"))
        self.client.post(reverse("reports:create"), self.entry_data(title="Ikkinchi"))
        self.assertEqual(list(Entry.objects.values_list("title", flat=True)), ["Birinchi", "Ikkinchi"])

    def test_reorder(self):
        self.subscribe()
        a, b, c = self.make(3)
        url = reverse("reports:reorder", args=[self.year.pk, self.dir.pk])
        r = self.client.post(url, json.dumps({"ids": [c.pk, a.pk, b.pk]}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(list(Entry.objects.values_list("pk", flat=True)), [c.pk, a.pk, b.pk])
        # hujjat ham shu tartibda
        r = self.client.get(reverse("reports:preview", args=[self.year.pk, self.dir.pk]))
        self.assertEqual([p["entry"].pk for p in r.context["pages"]], [c.pk, a.pk, b.pk])

    def test_reorder_rejects_foreign_or_partial_list(self):
        self.subscribe()
        a, b = self.make(2)
        other = User.objects.create_user("x", password="Test12345!")
        (foreign,) = self.make(1, user=other)
        url = reverse("reports:reorder", args=[self.year.pk, self.dir.pk])
        r = self.client.post(url, json.dumps({"ids": [b.pk, foreign.pk]}), content_type="application/json")
        self.assertEqual(r.status_code, 409)
        r = self.client.post(url, json.dumps({"ids": [b.pk]}), content_type="application/json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(list(Entry.objects.filter(user=self.user).values_list("pk", flat=True)), [a.pk, b.pk])

    def test_duplicate_copies_entry_and_images_right_after_original(self):
        self.subscribe()
        self.client.post(reverse("reports:create"), {**self.entry_data(title="Asl"), "images": [tp.png(), tp.png("b.png")]})
        self.client.post(reverse("reports:create"), self.entry_data(title="Keyingi"))
        orig = Entry.objects.get(title="Asl")
        r = self.client.post(reverse("reports:duplicate", args=[orig.pk]))
        self.assertEqual(r.status_code, 302)
        titles = list(Entry.objects.values_list("title", flat=True))
        self.assertEqual(titles, ["Asl", "Asl (nusxa)", "Keyingi"])
        copy = Entry.objects.get(title="Asl (nusxa)")
        self.assertEqual(copy.images.count(), 2)
        self.assertNotEqual(copy.images.first().image.name, orig.images.first().image.name)
        # nusxa o'chirilsa asl rasmlar joyida qoladi
        copy.delete()
        self.assertTrue(all(im.image.storage.exists(im.image.name) for im in orig.images.all()))

    def test_duplicate_others_entry_404(self):
        self.subscribe()
        other = User.objects.create_user("x", password="Test12345!")
        (foreign,) = self.make(1, user=other)
        self.assertEqual(self.client.post(reverse("reports:duplicate", args=[foreign.pk])).status_code, 404)

    # ------------------------------------------------------------ ko'rish
    def test_preview_renders_pages(self):
        self.subscribe()
        self.client.post(reverse("reports:create"), {**self.entry_data(title="Kitob kechasi"), "images": [tp.png()]})
        r = self.client.get(reverse("reports:preview", args=[self.year.pk, self.dir.pk]))
        self.assertContains(r, "Kitob kechasi")
        self.assertContains(r, 'class="sheet"', count=1)
        self.assertContains(r, "B.Yusupov")
        self.assertContains(r, "S.Ahmadjonov")
        r = self.client.get(reverse("reports:preview", args=[self.year.pk, 0]))  # barcha yo'nalishlar
        self.assertEqual(r.status_code, 200)

    def test_preview_requires_subscription(self):
        self.client.login(username="bobur", password="Test12345!")
        r = self.client.get(reverse("reports:preview", args=[self.year.pk, self.dir.pk]))
        self.assertEqual(r.status_code, 302)

    # ------------------------------------------------------------ statistika
    def seed_stats(self):
        d2 = Direction.objects.create(name="Sport", order=2)
        Direction.objects.create(name="Volontyorlik", order=3)
        s2 = User.objects.create_user("ali", password="x", first_name="Ali", last_name="Valiyev",
                                      faculty=self.other_fac, course="1")
        User.objects.create_user("vali", password="x", faculty=self.other_fac, course="1")  # faol emas
        self.make(3)
        self.make(1, direction=d2)
        self.make(1, user=s2, direction=d2)

    def test_stats_access(self):
        url = reverse("stats:index")
        self.client.login(username="bobur", password="Test12345!")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(reverse("stats:export")).status_code, 403)
        User.objects.create_user("dekan", password="Test12345!", is_staff=True)
        self.client.login(username="dekan", password="Test12345!")
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_stats_numbers(self):
        self.seed_stats()
        admin = User.objects.create_superuser("root", password="x")
        st = build_stats(resolve_scope(admin, {}))
        self.assertEqual(st.kpi["students"], 3)  # admin hisobga olinmaydi
        self.assertEqual(st.kpi["active"], 2)
        self.assertEqual(st.kpi["pages"], 5)
        facs = {f["name"]: f for f in st.faculties}
        self.assertEqual(facs["Iqtisodiyot"]["pages"], 4)
        self.assertEqual(facs["Energetika"]["active_pct"], 50)
        dirs = {d["name"]: d for d in st.directions}
        self.assertEqual(dirs["Sport"]["students"], 2)
        self.assertTrue(dirs["Volontyorlik"]["weak"])
        self.assertFalse(dirs["Sport"]["weak"])
        self.assertEqual(st.students[0]["n"], 4)
        # fakultet x yo'nalish
        row = next(r for r in st.matrix["rows"] if r["faculty"]["name"] == "Energetika")
        self.assertEqual(sum(c["value"] for c in row["cells"]), 1)
        # filtr: bosqich
        st = build_stats(resolve_scope(admin, {"course": "1"}))
        self.assertEqual(st.kpi["students"], 2)
        self.assertEqual(st.kpi["pages"], 1)

    def test_dean_sees_only_own_faculty(self):
        self.seed_stats()
        dean = User.objects.create_user("dekanat", password="Test12345!", managed_faculty=self.other_fac)
        self.client.login(username="dekanat", password="Test12345!")
        r = self.client.get(reverse("stats:index"), {"faculty": self.fac.pk})  # boshqasini so'rasa ham
        self.assertEqual(r.status_code, 200)
        st = r.context["st"]
        self.assertEqual(st.kpi["students"], 2)
        self.assertEqual([f["name"] for f in st.faculties], ["Energetika"])
        self.assertTrue(r.context["scope"].locked)
        self.assertContains(r, "Statistika")  # menyuda havola bor
        self.assertIsNotNone(dean)

    def test_stats_excel_export(self):
        self.seed_stats()
        User.objects.create_user("dekan", password="Test12345!", is_staff=True)
        self.client.login(username="dekan", password="Test12345!")
        r = self.client.get(reverse("stats:export"), {"year": self.year.pk})
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Umumiy", "Fakultetlar", "Yo‘nalishlar", "Fakultet×yo‘nalish", "Tyutorlar", "Talabalar",
                                         "Bosqichlar", "Dinamika"])
        ws = wb["Talabalar"]
        self.assertEqual(ws.cell(row=2, column=2).value, "Yusupov Bobur")
        self.assertEqual(ws.cell(row=2, column=10).value, 4)
        self.assertEqual(ws.max_row, 4)  # sarlavha + 3 talaba
        self.assertTrue(wb["Fakultetlar"]._charts)
        weak = [row[0].value for row in wb["Yo‘nalishlar"].iter_rows(min_row=2) if row[4].value]
        self.assertIn("Volontyorlik", weak)

    # ------------------------------------------------------------ PWA
    def test_pwa_endpoints(self):
        r = self.client.get(reverse("core:manifest"))
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertEqual(data["display"], "standalone")
        self.assertTrue(any(i.get("purpose") == "maskable" for i in data["icons"]))
        for icon in data["icons"]:
            self.assertEqual(self.client.get(icon["src"]).status_code, 200, icon["src"])
        r = self.client.get("/sw.js")
        self.assertEqual(r.status_code, 200)
        self.assertIn("javascript", r["Content-Type"])
        self.assertEqual(r["Service-Worker-Allowed"], "/")
        self.assertIn(b"/static/css/app.css", r.content)
        self.assertEqual(self.client.get("/offline/").status_code, 200)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'rel="manifest"')
        self.assertContains(r, "apple-touch-icon")


class FacultyStub(TestCase):
    """Fakultetsiz talabalar statistikani buzmasligi kerak."""

    def test_student_without_faculty(self):
        Faculty.objects.create(name="A fakulteti")
        User.objects.create_user("nofac", password="x")
        admin = User.objects.create_superuser("root", password="x")
        st = build_stats(resolve_scope(admin, {}))
        self.assertEqual(st.kpi["students"], 1)
        self.assertIn("Ko‘rsatilmagan", [f["short"] for f in st.faculties])


class AssetVersionTests(TestCase):
    def test_css_js_urls_are_versioned(self):
        from core.templatetags.assets import file_version

        r = self.client.get(reverse("core:home"))
        v = file_version("css/app.css")
        self.assertEqual(len(v), 10)
        self.assertContains(r, f"/static/css/app.css?v={v}")
        self.assertContains(r, f"/static/js/app.js?v={file_version('js/app.js')}")
        self.assertIn(f"/static/css/app.css?v={v}".encode(), self.client.get("/sw.js").content)
