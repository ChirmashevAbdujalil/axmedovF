from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Faculty, Tutor, User
from reports.docgen import PdfError, build_docx
from reports.models import AcademicYear, Entry
from reports.pages import build_pages
from reports.pdfgen import build_pdf
from reports.views import _filename
from stats.services import build_stats, resolve_scope

from .notify import decision_text, notify
from .permissions import can_review, students_scope

S = Entry.Status


def _area(view):
    """Tekshiruv paneli: faqat tyutor, dekan va adminlar uchun."""
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_reviewer_area:
            raise PermissionDenied("Bu bo‘lim tyutor, dekan va administratorlar uchun.")
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


def _year(request):
    years = list(AcademicYear.objects.all())
    yid = request.GET.get("year") or request.POST.get("year")
    year = next((y for y in years if str(y.pk) == str(yid)), None)
    year = year or next((y for y in years if y.is_default), None) or next((y for y in years if y.is_active), None)
    return years, year or (years[0] if years else None)


def _counts(year):
    f = Q(entries__year=year) if year else Q(pk__in=[])
    return {
        "total": Count("entries", filter=f),
        "approved": Count("entries", filter=f & Q(entries__status=S.APPROVED)),
        "pending": Count("entries", filter=f & Q(entries__status=S.PENDING)),
        "rejected": Count("entries", filter=f & Q(entries__status=S.REJECTED)),
    }


@_area
def home(request):
    user = request.user
    years, year = _year(request)
    base = students_scope(user)
    faculties = tutors = []
    if user.is_superuser or user.is_staff:
        faculties = list(Faculty.objects.all())
        if request.GET.get("faculty", "").isdigit():
            base = base.filter(faculty_id=request.GET["faculty"])
    if not user.is_tutor or user.is_superuser:
        tutors = Tutor.objects.select_related("faculty")
        if user.is_dean:
            tutors = tutors.filter(faculty_id=user.managed_faculty_id)
        elif request.GET.get("faculty", "").isdigit():
            tutors = tutors.filter(faculty_id=request.GET["faculty"])
        if request.GET.get("tutor", "").isdigit():
            base = base.filter(tutor_id=request.GET["tutor"])
    q = (request.GET.get("q") or "").strip()
    if q:
        base = base.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(username__icontains=q)
                           | Q(group__icontains=q) | Q(phone__icontains=q))
    if request.GET.get("course") in dict(User.Course.choices):
        base = base.filter(course=request.GET["course"])

    qs = base.select_related("faculty", "tutor").annotate(**_counts(year))
    holat = request.GET.get("holat", "")
    if holat == "pending":
        qs = qs.filter(pending__gt=0)
    elif holat == "rejected":
        qs = qs.filter(rejected__gt=0)
    elif holat == "approved":
        qs = qs.filter(total__gt=0, approved=F("total"))
    elif holat == "empty":
        qs = qs.filter(total=0)
    qs = qs.order_by("-pending", "last_name", "first_name")

    totals = Entry.objects.filter(user__in=base, year=year) if year else Entry.objects.none()
    summary = {
        "students": base.count(),
        "pages": totals.count(),
        "approved": totals.filter(status=S.APPROVED).count(),
        "pending": totals.filter(status=S.PENDING).count(),
        "rejected": totals.filter(status=S.REJECTED).count(),
    }
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    st = None
    if user.is_tutor and not user.is_superuser and year:
        # Tyutor paneli uchun ixcham statistika — faqat o'z talabalari (resolve_scope qulflaydi)
        st = build_stats(resolve_scope(user, {"year": year.pk}))
    return render(request, "review/home.html", {
        "st": st,
        "years": years, "year": year, "page": page, "summary": summary, "faculties": faculties,
        "tutors": tutors, "courses": User.Course.choices, "q": q, "holat": holat,
        "params": params.urlencode(),
    })


def _student_or_404(request, user_id):
    student = students_scope(request.user).filter(pk=user_id).select_related("faculty", "tutor").first()
    if not student:
        raise Http404("Talaba topilmadi yoki sizga biriktirilmagan")
    return student


def _student_entries(student, year):
    return (
        Entry.objects.filter(user=student, year=year)
        .select_related("direction", "year", "reviewed_by", "user__faculty", "user__tutor")
        .prefetch_related("images")
        .order_by("direction__order", "direction__name", "position", "created_at", "id")
    )


@_area
def student(request, user_id):
    student = _student_or_404(request, user_id)
    years, year = _year(request)
    entries = _student_entries(student, year) if year else Entry.objects.none()
    holat = request.GET.get("holat", "")
    if holat in dict(S.choices):
        entries = entries.filter(status=holat)
    counts = {k: 0 for k in ("approved", "pending", "rejected")}
    if year:
        for row in Entry.objects.filter(user=student, year=year).values("status").annotate(n=Count("id")):
            counts[row["status"]] = row["n"]
    return render(request, "review/student.html", {
        "student": student, "u": student, "years": years, "year": year, "pages": build_pages(entries),
        "can_review": can_review(request.user, student), "counts": counts, "holat": holat,
        "total": sum(counts.values()),
    })


def _back(entry_or_student, year, anchor=""):
    sid = entry_or_student.user_id if isinstance(entry_or_student, Entry) else entry_or_student.pk
    return redirect(reverse("review:student", args=[sid]) + f"?year={year.pk}" + anchor)


@_area
@require_POST
def decide(request, pk):
    entry = get_object_or_404(Entry.objects.select_related("user", "year", "direction"), pk=pk)
    _student_or_404(request, entry.user_id)
    if not can_review(request.user, entry.user):
        raise PermissionDenied("Faqat talabaning tyutori tasdiqlay oladi.")
    year = entry.year
    if not year.review_open:
        messages.error(request, "Tasdiqlash muddati hali boshlanmagan yoki tugagan.")
        return _back(entry, year, f"#r{entry.pk}")
    action = request.POST.get("action")
    comment = (request.POST.get("comment") or "").strip()[:1000]
    if action == "reject" and not comment:
        messages.error(request, "Rad etish uchun izoh yozing — talaba nimani tuzatishi kerakligini bilsin.")
        return _back(entry, year, f"#r{entry.pk}")
    with transaction.atomic():
        if action == "approve":
            entry.approve(request.user, comment)
            msg = f"✅ Tasdiqlandi. Kod: {entry.verify_code}"
        elif action == "reject":
            entry.reject(request.user, comment)
            msg = "❌ Rad etildi. Talabaga izoh bilan xabar yuborildi."
        else:
            raise Http404()
        entry.save(update_fields=["status", "review_comment", "reviewed_by", "reviewed_at", "verify_code"])
        notify(entry.user, decision_text(entry))
    messages.success(request, msg)
    return _back(entry, year, f"#r{entry.pk}")


@_area
@require_POST
def approve_all(request, user_id):
    student = _student_or_404(request, user_id)
    if not can_review(request.user, student):
        raise PermissionDenied("Faqat talabaning tyutori tasdiqlay oladi.")
    years, year = _year(request)
    if not year or not year.review_open:
        messages.error(request, "Tasdiqlash muddati hali boshlanmagan yoki tugagan.")
        return redirect("review:student", student.pk)
    with transaction.atomic():
        pending = list(Entry.objects.select_for_update().filter(user=student, year=year, status=S.PENDING))
        for e in pending:
            e.approve(request.user)
            e.save(update_fields=["status", "review_comment", "reviewed_by", "reviewed_at", "verify_code"])
        if pending:
            notify(student, f"✅ Tyutoringiz {len(pending)} ta sahifangizni tasdiqladi!\n\n"
                            f"Umumiy hujjatni qayta yuklab oling — sahifalar pastida tasdiq kodlari chiqadi.")
    messages.success(request, f"{len(pending)} ta sahifa tasdiqlandi.")
    return _back(student, year)


@_area
def student_download(request, user_id, fmt):
    if fmt not in ("docx", "pdf"):
        raise Http404()
    student = _student_or_404(request, user_id)
    years, year = _year(request)
    qs = _student_entries(student, year) if year else Entry.objects.none()
    if not qs.exists():
        messages.warning(request, "Bu talabada tanlangan o‘quv yili uchun hujjat yo‘q.")
        return redirect("review:student", student.pk)
    name = _filename(student.last_name, student.first_name, "Barcha_yonalishlar", year.name)
    title = f"{student.full_name} — {year.name}"
    if fmt == "pdf":
        try:
            data, ctype = build_pdf(qs, title=title), "application/pdf"
        except PdfError as exc:
            messages.error(request, f"{exc}. Word formatda yuklab oling.")
            return redirect("review:student", student.pk)
    else:
        data = build_docx(qs, core_title=title)
        ctype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    resp = HttpResponse(data, content_type=ctype)
    resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}.{fmt}"
    return resp


# ------------------------------------------------------------- ochiq tekshirish
VERIFY_LIMIT = 30  # bitta IP uchun 10 daqiqada


def _client_ip(request):
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR", "")


def verify(request, code=None):
    """Hujjat haqiqiyligini kod bo'yicha tekshirish — login talab qilinmaydi."""
    raw = code or request.GET.get("kod") or ""
    code = "".join(ch for ch in raw.upper() if ch.isalnum())[:6]
    if not code:
        return render(request, "review/verify.html", {"code": ""})
    if raw and not request.resolver_match.kwargs.get("code"):
        return redirect("review:verify_code", code=code)  # chiroyli manzil: /tekshirish/K7P2QX/

    key = f"verify:{_client_ip(request)}"
    tries = cache.get(key, 0)
    if tries >= VERIFY_LIMIT:
        return render(request, "review/verify.html", {"code": code, "limited": True}, status=429)
    cache.set(key, tries + 1, 600)

    entry = (
        Entry.objects.select_related("user__faculty", "user__tutor", "direction", "year", "reviewed_by")
        .prefetch_related("images")
        .filter(verify_code=code, status=S.APPROVED).first()
    )
    if entry and not entry.year.review_visible:
        entry = None
    return render(request, "review/verify.html", {"code": code, "entry": entry, "checked": True},
                  status=200 if entry else 404)
