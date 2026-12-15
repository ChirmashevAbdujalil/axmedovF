from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User, can_view_stats

from .excel import build_xlsx
from .services import build_stats, resolve_scope

STUDENT_ROWS = 400  # sahifadagi talabalar jadvali (to'liq ro'yxat — Excel'da)


def _guard(request):
    if not can_view_stats(request.user):
        raise PermissionDenied("Statistika faqat tyutor, dekanat va administratorlar uchun.")
    return resolve_scope(request.user, request.GET)


@login_required
def index(request):
    scope = _guard(request)
    st = build_stats(scope)
    return render(request, "stats/index.html", {
        "st": st, "scope": scope, "courses": User.Course.choices,
        "students_shown": st.students[:STUDENT_ROWS], "student_rows": STUDENT_ROWS,
        "series": st.timeline["series"],
    })


@login_required
def export_xlsx(request):
    scope = _guard(request)
    data = build_xlsx(build_stats(scope))
    parts = ["statistika", scope.year.name if scope.year else ""]
    if scope.tutor:
        parts.append(scope.tutor.last_name)
    elif scope.faculty:
        parts.append(scope.faculty.name)
    parts.append(f"{timezone.localdate():%Y-%m-%d}")
    name = "_".join(p for p in parts if p).replace(" ", "_").replace("/", "-")
    resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}.xlsx"
    return resp
