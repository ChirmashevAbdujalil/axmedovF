"""Dekanat statistikasi: fakultetlar, yo'nalishlar, tyutorlar va talabalar kesimida hisob-kitob.

Barcha hisoblar bitta joyda — sahifa ham, Excel eksport ham shu natijadan foydalanadi.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from django.db.models import Count, Q

from accounts.models import Faculty, Tutor, User
from reports.models import AcademicYear, Direction, Entry

# Ketma-ket (sequential) ko'k shkala: kam -> ko'p. Nol alohida neytral rangda.
HEAT_STEPS = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
HEAT_ZERO = "#f1f3f7"
COURSE_LABELS = dict(User.Course.choices)
WEAK_RATIO = 0.5  # o'rtacha qamrovning yarmidan past bo'lsa — "sust"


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


@dataclass
class Scope:
    """Foydalanuvchi ko'ra oladigan doira va tanlangan filtrlar."""

    years: list
    year: AcademicYear | None
    faculties: list  # tanlash mumkin bo'lgan fakultetlar
    faculty: Faculty | None  # tanlangan (yoki majburiy) fakultet
    course: str
    locked: bool  # dekanat xodimi — fakultetni o'zgartira olmaydi

    @property
    def label(self):
        parts = [self.year.name if self.year else "—"]
        parts.append(self.faculty.name if self.faculty else "Barcha fakultetlar")
        if self.course:
            parts.append(COURSE_LABELS.get(self.course, self.course))
        return " · ".join(parts)

    def query(self, **extra):
        q = {}
        if self.year:
            q["year"] = self.year.pk
        if self.faculty and not self.locked:
            q["faculty"] = self.faculty.pk
        if self.course:
            q["course"] = self.course
        q.update(extra)
        return q


def resolve_scope(user, params) -> Scope:
    years = list(AcademicYear.objects.all())
    year_id = params.get("year")
    year = next((y for y in years if str(y.pk) == str(year_id)), None)
    year = year or next((y for y in years if y.is_default), None) or next((y for y in years if y.is_active), None)
    year = year or (years[0] if years else None)

    locked = bool(user.managed_faculty_id) and not user.is_superuser
    if locked:
        faculties = [user.managed_faculty]
        faculty = user.managed_faculty
    else:
        faculties = list(Faculty.objects.filter(Q(is_active=True) | Q(students__isnull=False)).distinct())
        fid = params.get("faculty")
        faculty = next((f for f in faculties if str(f.pk) == str(fid)), None)

    course = params.get("course") or ""
    if course not in COURSE_LABELS:
        course = ""
    return Scope(years=years, year=year, faculties=faculties, faculty=faculty, course=course, locked=locked)


@dataclass
class Stats:
    scope: Scope
    kpi: dict = field(default_factory=dict)
    faculties: list = field(default_factory=list)
    directions: list = field(default_factory=list)
    matrix: dict = field(default_factory=dict)
    tutors: list = field(default_factory=list)
    students: list = field(default_factory=list)


def build_stats(scope: Scope) -> Stats:
    st = Stats(scope=scope)
    students_qs = User.objects.filter(role=User.Role.STUDENT, is_staff=False, is_superuser=False, is_active=True,
                                      managed_faculty__isnull=True)
    if scope.faculty:
        students_qs = students_qs.filter(faculty=scope.faculty)
    if scope.course:
        students_qs = students_qs.filter(course=scope.course)

    year_q = Q(entries__year=scope.year) if scope.year else Q(pk__in=[])
    rows = list(
        students_qs.annotate(
            n=Count("entries", filter=year_q),
            dirs=Count("entries__direction", filter=year_q, distinct=True),
            approved=Count("entries", filter=year_q & Q(entries__status=Entry.Status.APPROVED)),
        )
        .values(
            "id", "username", "first_name", "last_name", "phone", "course", "group",
            "faculty_id", "faculty__name", "tutor_id", "tutor__last_name", "tutor__first_name",
            "telegram__is_subscribed", "n", "dirs", "approved",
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
    st.kpi = {
        "students": total,
        "verified": verified,
        "verified_pct": pct(verified, total),
        "active": active,
        "active_pct": pct(active, total),
        "pages": pages,
        "avg": round(pages / active, 1) if active else 0,
        "inactive": total - active,
        "approved": approved,
        "approved_pct": pct(approved, pages),
        "review_state": scope.year.review_state if scope.year else "not_set",
    }

    # --- Fakultetlar ---
    fac_map = {}
    for f in scope.faculties if not scope.faculty else [scope.faculty]:
        fac_map[f.pk] = {"id": f.pk, "name": f.name, "short": short_faculty(f.name), "students": 0, "active": 0, "pages": 0, "approved": 0}
    for r in rows:
        key = r["faculty_id"]
        if key not in fac_map:
            fac_map[key] = {
                "id": key, "name": r["faculty__name"] or "Fakultet ko‘rsatilmagan",
                "short": short_faculty(r["faculty__name"]) or "Ko‘rsatilmagan", "students": 0, "active": 0, "pages": 0,
                "approved": 0,
            }
        fac_map[key]["students"] += 1
        fac_map[key]["active"] += 1 if r["n"] else 0
        fac_map[key]["pages"] += r["n"]
        fac_map[key]["approved"] += r["approved"]
    facs = sorted(fac_map.values(), key=lambda x: (-x["pages"], -x["active"], x["name"]))
    max_pages = max([f["pages"] for f in facs] or [0])
    for f in facs:
        f["active_pct"] = pct(f["active"], f["students"])
        f["bar"] = pct(f["pages"], max_pages)
        f["avg"] = round(f["pages"] / f["active"], 1) if f["active"] else 0
        f["approved_pct"] = pct(f["approved"], f["pages"])
    st.faculties = facs

    # --- Yo'nalishlar ---
    by_dir = {
        d["direction"]: d
        for d in entries.values("direction").annotate(pages=Count("id"), students=Count("user", distinct=True))
    }
    dirs = list(Direction.objects.filter(Q(is_active=True) | Q(pk__in=list(by_dir))).distinct())
    drows = []
    for d in dirs:
        agg = by_dir.get(d.pk, {})
        drows.append({
            "id": d.pk, "name": d.name, "icon": d.icon,
            "pages": agg.get("pages", 0), "students": agg.get("students", 0),
        })
    max_dp = max([d["pages"] for d in drows] or [0])
    for d in drows:
        d["coverage"] = pct(d["students"], active)
        d["bar"] = pct(d["pages"], max_dp)
    avg_cov = sum(d["coverage"] for d in drows) / len(drows) if drows else 0
    for d in drows:
        d["weak"] = bool(active) and (d["pages"] == 0 or d["coverage"] < avg_cov * WEAK_RATIO)
    drows.sort(key=lambda x: (-x["pages"], x["name"]))
    st.directions = drows

    # --- Fakultet x yo'nalish ---
    cells = {(c["user__faculty"], c["direction"]): c["n"] for c in entries.values("user__faculty", "direction").annotate(n=Count("id"))}
    vmax = max(cells.values() or [0])
    matrix_rows = []
    for f in facs:
        row = []
        for d in drows:
            v = cells.get((f["id"], d["id"]), 0)
            bg, fg = heat(v, vmax)
            row.append({"value": v, "bg": bg, "fg": fg, "direction": d["name"]})
        matrix_rows.append({"faculty": f, "cells": row, "total": f["pages"]})
    st.matrix = {
        "rows": matrix_rows, "cols": drows, "max": vmax,
        "legend": [{"bg": c} for c in HEAT_STEPS], "zero": HEAT_ZERO,
    }

    # --- Tyutorlar ---
    tut = {}
    tutors_qs = Tutor.objects.select_related("faculty")
    if scope.faculty:
        tutors_qs = tutors_qs.filter(faculty=scope.faculty)
    for t in tutors_qs.filter(is_active=True):
        tut[t.pk] = {"name": f"{t.last_name} {t.first_name}".strip(), "faculty": short_faculty(t.faculty.name),
                     "students": 0, "active": 0, "pages": 0, "approved": 0}
    for r in rows:
        if not r["tutor_id"]:
            continue
        if r["tutor_id"] not in tut:
            t = Tutor.objects.select_related("faculty").filter(pk=r["tutor_id"]).first()
            tut[r["tutor_id"]] = {"name": r["tutor"], "faculty": short_faculty(t.faculty.name) if t else "",
                                  "students": 0, "active": 0, "pages": 0, "approved": 0}
        x = tut[r["tutor_id"]]
        x["students"] += 1
        x["active"] += 1 if r["n"] else 0
        x["pages"] += r["n"]
        x["approved"] += r["approved"]
    for x in tut.values():
        x["active_pct"] = pct(x["active"], x["students"])
        x["approved_pct"] = pct(x["approved"], x["pages"])
    st.tutors = sorted(tut.values(), key=lambda x: (-x["pages"], -x["active_pct"], x["name"]))
    return st
