"""Statistika: fakultetlar, tyutorlar, guruhlar, yo'nalishlar, bosqichlar va vaqt kesimida hisob-kitob.

Kim nimani ko'radi (resolve_scope):
  * bosh admin / xodim — hamma fakultetlar (fakultet, tyutor, guruh bo'yicha filtrlash mumkin);
  * dekan            — faqat o'z fakulteti (fakultet qulflangan);
  * tyutor           — faqat o'ziga biriktirilgan talabalar (tyutor qulflangan).

Barcha hisoblar bitta joyda — sahifa ham, Excel eksport ham shu natijadan foydalanadi.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, Max, Q
from django.db.models.functions import TruncWeek
from django.utils import timezone

from accounts.models import Faculty, Tutor, User
from reports.models import AcademicYear, Direction, Entry

S = Entry.Status

# Ketma-ket (sequential) ko'k shkala: kam -> ko'p. Nol alohida neytral rangda.
HEAT_STEPS = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
HEAT_ZERO = "#f1f3f7"
COURSE_LABELS = dict(User.Course.choices)
WEAK_RATIO = 0.5  # o'rtacha qamrovning yarmidan past bo'lsa — "sust"
TIMELINE_WEEKS = 16
BUCKETS = [("0", 0, 0), ("1", 1, 1), ("2–3", 2, 3), ("4–5", 4, 5), ("6–10", 6, 10), ("11+", 11, 10 ** 9)]
DIMENSIONS = {
    "faculty": ("Fakultet", "Fakultetlar"),
    "tutor": ("Tyutor", "Tyutorlar"),
    "group": ("Guruh", "Guruhlar"),
}


def short_faculty(name: str) -> str:
    name = (name or "").strip()
    return name[: -len(" fakulteti")] if name.lower().endswith(" fakulteti") else name


def pct(part, whole) -> int:
    return round(100 * part / whole) if whole else 0


def heat(value: int, vmax: int):
    """Qiymat -> (fon rangi, matn rangi)."""
    if not value or not vmax:
        return HEAT_ZERO, "#6b7280"
    idx = min(len(HEAT_STEPS) - 1, math.ceil(value / vmax * len(HEAT_STEPS)) - 1)
    return HEAT_STEPS[idx], ("#ffffff" if idx >= 3 else "#0b1f3a")


def nice_max(v: int) -> int:
    """O'q uchun "chiroyli" yuqori chegara (4, 10, 20, 50, 100, ...): o'rtasi ham butun son."""
    if v <= 4:
        return 4
    exp = 10 ** int(math.floor(math.log10(v)))
    for m in (1, 2, 4, 5, 10):
        if v <= m * exp:
            return int(m * exp)
    return int(10 * exp)


# =====================================================================
#  Ko'rish doirasi
# =====================================================================
@dataclass
class Scope:
    """Foydalanuvchi ko'ra oladigan doira va tanlangan filtrlar."""

    years: list
    year: AcademicYear | None
    faculties: list  # tanlash mumkin bo'lgan fakultetlar
    faculty: Faculty | None  # tanlangan (yoki majburiy) fakultet
    course: str
    locked: bool  # fakultet qulflangan (dekan yoki tyutor)
    role: str = "admin"  # admin | dean | tutor
    tutors: list = field(default_factory=list)  # tanlash mumkin bo'lgan tyutorlar
    tutor: Tutor | None = None
    tutor_locked: bool = False
    groups: list = field(default_factory=list)
    group: str = ""

    @property
    def dimension(self):
        """Asosiy kesim: hamma fakultetlar -> fakultet; bitta fakultet -> tyutor; bitta tyutor -> guruh."""
        if self.tutor:
            return "group"
        if self.faculty:
            return "tutor"
        return "faculty"

    @property
    def dim_label(self):
        return DIMENSIONS[self.dimension][0]

    @property
    def dim_plural(self):
        return DIMENSIONS[self.dimension][1]

    @property
    def label(self):
        parts = [self.year.name if self.year else "—"]
        parts.append(self.faculty.name if self.faculty else "Barcha fakultetlar")
        if self.tutor:
            parts.append(f"tyutor: {self.tutor.last_name} {self.tutor.first_name}".strip())
        if self.group:
            parts.append(f"guruh: {self.group}")
        if self.course:
            parts.append(COURSE_LABELS.get(self.course, self.course))
        return " · ".join(parts)

    def query(self, **extra):
        q = {}
        if self.year:
            q["year"] = self.year.pk
        if self.faculty and not self.locked:
            q["faculty"] = self.faculty.pk
        if self.tutor and not self.tutor_locked:
            q["tutor"] = self.tutor.pk
        if self.group:
            q["group"] = self.group
        if self.course:
            q["course"] = self.course
        q.update(extra)
        return q


def stats_role(user):
    """Statistikada kim sifatida ko'radi: admin, dean, tutor yoki None (ruxsat yo'q)."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return "admin"
    if user.managed_faculty_id and user.role != User.Role.TUTOR:
        return "dean"
    if user.is_staff:
        return "admin"
    if user.is_tutor:
        return "tutor"
    return None


def student_base():
    return User.objects.filter(role=User.Role.STUDENT, is_staff=False, is_superuser=False, is_active=True,
                               managed_faculty__isnull=True)


def resolve_scope(user, params) -> Scope:
    years = list(AcademicYear.objects.all())
    year_id = params.get("year")
    year = next((y for y in years if str(y.pk) == str(year_id)), None)
    year = year or next((y for y in years if y.is_default), None) or next((y for y in years if y.is_active), None)
    year = year or (years[0] if years else None)

    role = stats_role(user) or "admin"
    tutor, tutors, tutor_locked = None, [], False
    if role == "tutor":
        tutor = user.tutor_profile
        tutors, tutor_locked = [tutor], True
        faculties, faculty, locked = [tutor.faculty], tutor.faculty, True
    elif role == "dean":
        faculties, faculty, locked = [user.managed_faculty], user.managed_faculty, True
    else:
        faculties = list(Faculty.objects.filter(Q(is_active=True) | Q(students__isnull=False)).distinct())
        fid = params.get("faculty")
        faculty, locked = next((f for f in faculties if str(f.pk) == str(fid)), None), False

    if faculty and not tutor_locked:
        tutors = list(Tutor.objects.filter(faculty=faculty).filter(Q(is_active=True) | Q(students__isnull=False))
                      .distinct().order_by("last_name", "first_name"))
        tid = params.get("tutor")
        tutor = next((t for t in tutors if str(t.pk) == str(tid)), None)

    groups, group = [], ""
    if tutor:
        groups = sorted(set(student_base().filter(tutor=tutor).exclude(group="").values_list("group", flat=True)))
        group = params.get("group") or ""
        if group not in groups:
            group = ""

    course = params.get("course") or ""
    if course not in COURSE_LABELS:
        course = ""
    return Scope(years=years, year=year, faculties=faculties, faculty=faculty, course=course, locked=locked,
                 role=role, tutors=tutors, tutor=tutor, tutor_locked=tutor_locked, groups=groups, group=group)


# =====================================================================
#  Hisob-kitob
# =====================================================================
@dataclass
class Stats:
    scope: Scope
    kpi: dict = field(default_factory=dict)
    faculties: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    directions: list = field(default_factory=list)
    matrix: dict = field(default_factory=dict)
    tutors: list = field(default_factory=list)
    students: list = field(default_factory=list)
    courses: list = field(default_factory=list)
    buckets: list = field(default_factory=list)
    buckets_max: int = 0
    buckets_mid: int = 0
    timeline: dict = field(default_factory=dict)


def _empty_seg(key, name, short=None):
    return {"id": key, "name": name, "short": short or name, "students": 0, "active": 0, "pages": 0,
            "approved": 0, "pending": 0, "rejected": 0, "verified": 0}


def _add(seg, r):
    seg["students"] += 1
    seg["active"] += 1 if r["n"] else 0
    seg["pages"] += r["n"]
    seg["approved"] += r["approved"]
    seg["pending"] += r["pending"]
    seg["rejected"] += r["rejected"]
    seg["verified"] += 1 if r["telegram__is_subscribed"] else 0


def _finish(segs, sort=True):
    max_pages = max([s["pages"] for s in segs] or [0])
    for s in segs:
        s["active_pct"] = pct(s["active"], s["students"])
        s["bar"] = pct(s["pages"], max_pages)
        s["avg"] = round(s["pages"] / s["active"], 1) if s["active"] else 0
        s["approved_pct"] = pct(s["approved"], s["pages"])
        s["reviewed_pct"] = pct(s["approved"] + s["rejected"], s["pages"])
        # tasdiqlash holati — 100% ga to'ldirilgan ustun qismlari
        s["w_ok"] = s["approved"] * 100 / s["pages"] if s["pages"] else 0
        s["w_no"] = s["rejected"] * 100 / s["pages"] if s["pages"] else 0
        s["w_wait"] = s["pending"] * 100 / s["pages"] if s["pages"] else 0
    if sort:
        segs.sort(key=lambda x: (-x["pages"], -x["active"], x["name"]))
    return segs


def _seg_key(dim, r):
    if dim == "faculty":
        name = r["faculty__name"] or "Fakultet ko‘rsatilmagan"
        return r["faculty_id"], name, short_faculty(r["faculty__name"]) or "Ko‘rsatilmagan"
    if dim == "tutor":
        name = r["tutor"] or "Tyutor tanlanmagan"
        return r["tutor_id"], name, name
    name = r["group"] or "Guruh ko‘rsatilmagan"
    return r["group"] or "", name, name


def _segments(rows, dim, scope):
    segs = {}
    if dim == "faculty":
        for f in (scope.faculties if not scope.faculty else [scope.faculty]):
            segs[f.pk] = _empty_seg(f.pk, f.name, short_faculty(f.name))
    elif dim == "tutor":
        for t in scope.tutors:
            segs[t.pk] = _empty_seg(t.pk, f"{t.last_name} {t.first_name}".strip())
    for r in rows:
        key, name, short = _seg_key(dim, r)
        if key not in segs:
            segs[key] = _empty_seg(key, name, short)
        _add(segs[key], r)
    return _finish(list(segs.values()))


def _timeline(students_qs, entries):
    """Haftalik dinamika: qo'shilgan sahifalar, ro'yxatdan o'tganlar, tyutor qarorlari."""
    today = timezone.localdate()
    this_week = today - timedelta(days=today.weekday())

    def weekly(qs, field_name):
        out = {}
        for row in qs.annotate(w=TruncWeek(field_name)).values("w").annotate(n=Count("id")).order_by():
            if row["w"]:
                w = row["w"].date() if hasattr(row["w"], "date") else row["w"]
                out[w] = out.get(w, 0) + row["n"]
        return out

    pages = weekly(entries, "created_at")
    regs = weekly(students_qs, "date_joined")
    decisions = weekly(entries.filter(status__in=[S.APPROVED, S.REJECTED]).exclude(reviewed_at=None), "reviewed_at")
    first = min([*pages, *regs, *decisions] or [this_week])
    start = max(min(first, this_week), this_week - timedelta(weeks=TIMELINE_WEEKS - 1))
    weeks = []
    w = start
    while w <= this_week:
        weeks.append(w)
        w += timedelta(weeks=1)
    before = sum(v for k, v in pages.items() if k < start)  # oynadan oldingi sahifalar (yig'indi uchun)
    every = max(1, math.ceil(len(weeks) / 8))  # o'qda ~8 ta yozuv

    def series(key, label, unit, data, cumulative=False):
        vals = [data.get(wk, 0) for wk in weeks]
        top = nice_max(max(vals or [0]))
        bars, run = [], before
        for i, (wk, v) in enumerate(zip(weeks, vals)):
            run += v
            tip = f"{wk:%d.%m} – {(wk + timedelta(days=6)):%d.%m.%Y}\n{v} {unit}"
            if cumulative:
                tip += f" · jami {run}"
            if wk == this_week:
                tip += "\n(joriy hafta, hali tugamagan)"
            bars.append({"h": v * 100 / top, "v": v, "tip": tip, "label": f"{wk:%d.%m}",
                         "show_label": (len(weeks) - 1 - i) % every == 0, "current": wk == this_week})
        return {"key": key, "label": label, "unit": unit, "total": sum(vals), "max": top, "mid": top // 2,
                "bars": bars, "last": vals[-1] if vals else 0, "prev": vals[-2] if len(vals) > 1 else 0}

    return {
        "series": [
            series("pages", "Qo‘shilgan sahifalar", "sahifa", pages, cumulative=True),
            series("regs", "Ro‘yxatdan o‘tganlar", "talaba", regs),
            series("decisions", "Tyutor qarorlari", "qaror", decisions),
        ],
        "weeks": len(weeks),
    }


def build_stats(scope: Scope) -> Stats:
    st = Stats(scope=scope)
    students_qs = student_base()
    if scope.tutor:
        students_qs = students_qs.filter(tutor=scope.tutor)
    elif scope.faculty:
        students_qs = students_qs.filter(faculty=scope.faculty)
    if scope.group:
        students_qs = students_qs.filter(group=scope.group)
    if scope.course:
        students_qs = students_qs.filter(course=scope.course)

    year_q = Q(entries__year=scope.year) if scope.year else Q(pk__in=[])
    rows = list(
        students_qs.annotate(
            n=Count("entries", filter=year_q),
            dirs=Count("entries__direction", filter=year_q, distinct=True),
            approved=Count("entries", filter=year_q & Q(entries__status=S.APPROVED)),
            pending=Count("entries", filter=year_q & Q(entries__status=S.PENDING)),
            rejected=Count("entries", filter=year_q & Q(entries__status=S.REJECTED)),
            last=Max("entries__updated_at", filter=year_q),
        )
        .values(
            "id", "username", "first_name", "last_name", "phone", "course", "group", "date_joined",
            "faculty_id", "faculty__name", "tutor_id", "tutor__last_name", "tutor__first_name",
            "telegram__is_subscribed", "n", "dirs", "approved", "pending", "rejected", "last",
        )
        .order_by("-n", "last_name", "first_name")
    )
    for r in rows:
        r["full_name"] = f"{r['last_name']} {r['first_name']}".strip() or r["username"]
        r["tutor"] = f"{r['tutor__last_name'] or ''} {r['tutor__first_name'] or ''}".strip()
        r["course_label"] = COURSE_LABELS.get(r["course"], "")
        r["faculty_short"] = short_faculty(r["faculty__name"] or "")
    st.students = rows

    entries = Entry.objects.filter(year=scope.year, user__in=students_qs) if scope.year else Entry.objects.none()
    total = len(rows)
    active = sum(1 for r in rows if r["n"])
    pages = sum(r["n"] for r in rows)
    verified = sum(1 for r in rows if r["telegram__is_subscribed"])
    approved = sum(r["approved"] for r in rows)
    pending = sum(r["pending"] for r in rows)
    rejected = sum(r["rejected"] for r in rows)
    week_ago = timezone.now() - timedelta(days=7)
    st.kpi = {
        "students": total,
        "verified": verified,
        "verified_pct": pct(verified, total),
        "active": active,
        "active_pct": pct(active, total),
        "pages": pages,
        "avg": round(pages / active, 1) if active else 0,
        "avg_dirs": round(sum(r["dirs"] for r in rows) / active, 1) if active else 0,
        "inactive": total - active,
        "approved": approved,
        "pending": pending,
        "rejected": rejected,
        "approved_pct": pct(approved, pages),
        "reviewed_pct": pct(approved + rejected, pages),
        "w_ok": approved * 100 / pages if pages else 0,
        "w_no": rejected * 100 / pages if pages else 0,
        "w_wait": pending * 100 / pages if pages else 0,
        "with_rejected": sum(1 for r in rows if r["rejected"]),
        "with_pending": sum(1 for r in rows if r["pending"]),
        "no_tg": total - verified,
        "new_students_week": sum(1 for r in rows if r["date_joined"] >= week_ago),
        "pages_week": entries.filter(created_at__gte=week_ago).count(),
        "review_state": scope.year.review_state if scope.year else "not_set",
    }

    # --- Kesimlar ---
    st.faculties = _segments(rows, "faculty", scope)
    st.segments = st.faculties if scope.dimension == "faculty" else _segments(rows, scope.dimension, scope)
    drill = {"faculty": "faculty", "tutor": "tutor", "group": "group"}[scope.dimension]
    for s in st.segments:  # bosilganda shu kesimga "chuqurroq" kirish havolasi
        s["link"] = urlencode(scope.query(**{drill: s["id"]})) if s["id"] not in (None, "") else ""

    # --- Yo'nalishlar ---
    by_dir = {
        d["direction"]: d
        for d in entries.values("direction").annotate(
            pages=Count("id"), students=Count("user", distinct=True),
            approved=Count("id", filter=Q(status=S.APPROVED))).order_by()
    }
    dirs = list(Direction.objects.filter(Q(is_active=True) | Q(pk__in=list(by_dir))).distinct())
    drows = []
    for d in dirs:
        agg = by_dir.get(d.pk, {})
        drows.append({
            "id": d.pk, "name": d.name, "icon": d.icon,
            "pages": agg.get("pages", 0), "students": agg.get("students", 0), "approved": agg.get("approved", 0),
        })
    max_dp = max([d["pages"] for d in drows] or [0])
    for d in drows:
        d["coverage"] = pct(d["students"], active)
        d["bar"] = pct(d["pages"], max_dp)
        d["approved_pct"] = pct(d["approved"], d["pages"])
    avg_cov = sum(d["coverage"] for d in drows) / len(drows) if drows else 0
    for d in drows:
        d["weak"] = bool(active) and (d["pages"] == 0 or d["coverage"] < avg_cov * WEAK_RATIO)
    drows.sort(key=lambda x: (-x["pages"], x["name"]))
    st.directions = drows

    # --- Kesim x yo'nalish (issiqlik xaritasi) ---
    seg_of = {r["id"]: _seg_key(scope.dimension, r)[0] for r in rows}
    cells = {}
    for c in entries.values("user_id", "direction").annotate(n=Count("id")).order_by():
        key = (seg_of.get(c["user_id"]), c["direction"])
        cells[key] = cells.get(key, 0) + c["n"]
    vmax = max(cells.values() or [0])
    matrix_rows = []
    for s in st.segments:
        row = []
        for d in drows:
            v = cells.get((s["id"], d["id"]), 0)
            bg, fg = heat(v, vmax)
            row.append({"value": v, "bg": bg, "fg": fg, "direction": d["name"]})
        matrix_rows.append({"segment": s, "faculty": s, "cells": row, "total": s["pages"]})
    st.matrix = {
        "rows": matrix_rows, "cols": drows, "max": vmax, "label": scope.dim_label,
        "legend": [{"bg": c} for c in HEAT_STEPS], "zero": HEAT_ZERO,
    }

    # --- Tyutorlar (faollik va tekshiruv) ---
    tut = {}
    tutors_qs = Tutor.objects.select_related("faculty")
    if scope.tutor:
        tutors_qs = tutors_qs.filter(pk=scope.tutor.pk)
    elif scope.faculty:
        tutors_qs = tutors_qs.filter(faculty=scope.faculty)
    for t in tutors_qs.filter(is_active=True):
        tut[t.pk] = _empty_seg(t.pk, f"{t.last_name} {t.first_name}".strip())
        tut[t.pk]["faculty"] = short_faculty(t.faculty.name)
    for r in rows:
        if not r["tutor_id"]:
            continue
        if r["tutor_id"] not in tut:
            t = Tutor.objects.select_related("faculty").filter(pk=r["tutor_id"]).first()
            tut[r["tutor_id"]] = _empty_seg(r["tutor_id"], r["tutor"])
            tut[r["tutor_id"]]["faculty"] = short_faculty(t.faculty.name) if t else ""
        _add(tut[r["tutor_id"]], r)
    st.tutors = sorted(_finish(list(tut.values()), sort=False),
                       key=lambda x: (-x["pages"], -x["active_pct"], x["name"]))

    # --- Bosqichlar ---
    crs = {v: _empty_seg(v, label) for v, label in User.Course.choices}
    for r in rows:
        if r["course"] in crs:
            _add(crs[r["course"]], r)
    st.courses = [c for c in _finish(list(crs.values()), sort=False) if c["students"]]

    # --- Faollik taqsimoti: talabalar nechta sahifa tayyorlagan ---
    counts = [sum(1 for r in rows if lo <= r["n"] <= hi) for _, lo, hi in BUCKETS]
    top = nice_max(max(counts or [0]))
    st.buckets = [{"label": lbl, "v": v, "h": v * 100 / top, "pct": pct(v, total), "zero": lo == 0}
                  for (lbl, lo, _), v in zip(BUCKETS, counts)]
    st.buckets_max, st.buckets_mid = top, top // 2

    st.timeline = _timeline(students_qs, entries)
    return st
