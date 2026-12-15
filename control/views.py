"""Superadmin uchun boshqaruv paneli — Django admin'ga kirmasdan, platformaning o'zida.

Bo'limlar: umumiy ko'rinish (+ tasdiqlash muddati), o'quv yillari, yo'nalishlar,
fakultetlar (dekan loginlari), tyutorlar (loginlar), foydalanuvchilar, Telegram kanallar.
"""
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Max, ProtectedError, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Faculty, Tutor, User
from accounts.staff import Credential, credentials_xlsx, ensure_dean_account, ensure_tutor_account, gen_password
from reports.models import AcademicYear, Direction, Entry
from tg.models import Channel, TelegramLink

from .forms import ChannelForm, DirectionForm, FacultyForm, ReviewPeriodForm, TutorForm, UserForm, YearForm

S = Entry.Status


def superuser_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied("Boshqaruv paneli faqat bosh administrator uchun.")
        return view(request, *args, **kwargs)

    return wrapped


def students_qs():
    return User.objects.filter(role=User.Role.STUDENT, is_staff=False, is_superuser=False, managed_faculty__isnull=True)


def _current_year(request=None):
    years = list(AcademicYear.objects.all())
    yid = request and (request.GET.get("year") or request.POST.get("year"))
    year = next((y for y in years if str(y.pk) == str(yid)), None) if yid else None
    year = year or next((y for y in years if y.is_default), None) or next((y for y in years if y.is_active), None)
    return years, year or (years[0] if years else None)


def _page(request, qs, per=30):
    page = Paginator(qs, per).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page, params.urlencode()


def _edit(request, form_class, instance, *, section, title, back, extra=None):
    """Umumiy yaratish/tahrirlash sahifasi."""
    form = form_class(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"Saqlandi: {obj}")
        return redirect(request.POST.get("next") or back)
    return render(request, "control/form.html", {
        "form": form, "obj": instance, "section": section, "title": title, "back": back, **(extra or {}),
    })


def _delete(request, obj, back, guard=None):
    """O'chirish (faqat POST). guard -> xato matni bo'lsa o'chirilmaydi."""
    if request.method != "POST":
        return redirect(back)
    reason = guard(obj) if guard else None
    if reason:
        messages.error(request, reason)
        return redirect(back)
    name = str(obj)
    try:
        obj.delete()
    except ProtectedError:
        messages.error(request, f"“{name}” o‘chirilmadi: unga bog‘langan hujjatlar bor. Uni “faol emas” qilib qo‘ying.")
        return redirect(back)
    messages.success(request, f"O‘chirildi: {name}")
    return redirect(back)


# =====================================================================
#  Umumiy ko'rinish + tasdiqlash muddati
# =====================================================================
@superuser_required
def home(request):
    years, year = _current_year(request)
    students = students_qs()
    entries = Entry.objects.filter(year=year) if year else Entry.objects.none()
    by_status = {r["status"]: r["n"] for r in entries.values("status").annotate(n=Count("id"))}
    tutors = Tutor.objects.filter(is_active=True)
    faculties = Faculty.objects.filter(is_active=True)
    deans = User.objects.filter(role=User.Role.DEAN, managed_faculty__isnull=False)
    channels = Channel.objects.filter(is_active=True)
    stats = {
        "students": students.count(),
        "active_students": students.filter(entries__year=year).distinct().count() if year else 0,
        "entries": sum(by_status.values()),
        "approved": by_status.get(S.APPROVED, 0),
        "pending": by_status.get(S.PENDING, 0),
        "rejected": by_status.get(S.REJECTED, 0),
        "tutors": tutors.count(),
        "tutors_login": tutors.filter(user__isnull=False).count(),
        "faculties": faculties.count(),
        "deans_login": faculties.filter(pk__in=deans.values("managed_faculty")).count(),
        "channels": channels.count(),
        "linked": TelegramLink.objects.exclude(telegram_id=None).filter(user__in=students).count(),
    }
    stats["approved_pct"] = round(stats["approved"] * 100 / stats["entries"]) if stats["entries"] else 0
    checklist = [
        ("O‘quv yili qo‘shilgan va standart qilib belgilangan", bool(year and year.is_default), "control:years"),
        ("Yo‘nalishlar kiritilgan", Direction.objects.filter(is_active=True).exists(), "control:directions"),
        ("Fakultetlar va tyutorlar kiritilgan", stats["faculties"] > 0 and stats["tutors"] > 0, "control:faculties"),
        ("Telegram bot ulangan", bool(settings.TELEGRAM_BOT_TOKEN), "tg:setup"),
        ("Majburiy obuna kanallari qo‘shilgan", stats["channels"] > 0, "control:channels"),
        ("Hamma tyutorlarga login berilgan", stats["tutors"] > 0 and stats["tutors_login"] == stats["tutors"], "control:tutors"),
        ("Hamma dekanlarga login berilgan", stats["faculties"] > 0 and stats["deans_login"] == stats["faculties"], "control:faculties"),
        ("Tasdiqlash muddati belgilangan", bool(year and year.review_starts_at), "#muddat"),
    ]
    recent_students = students.select_related("faculty").order_by("-date_joined")[:6]
    recent_decisions = (entries.exclude(status=S.PENDING).exclude(reviewed_at=None)
                        .select_related("user", "reviewed_by", "direction").order_by("-reviewed_at")[:6])
    return render(request, "control/home.html", {
        "section": "home", "years": years, "year": year, "stats": stats,
        "period_form": ReviewPeriodForm(instance=year) if year else None,
        "checklist": checklist, "checklist_done": sum(1 for c in checklist if c[1]),
        "recent_students": recent_students, "recent_decisions": recent_decisions,
        "now": timezone.localtime(),
    })


@superuser_required
@require_POST
def period(request, pk):
    """Tasdiqlash muddatini belgilash: saqlash / hozir boshlash / hozir yakunlash / bekor qilish."""
    year = get_object_or_404(AcademicYear, pk=pk)
    back = reverse("control:home") + f"?year={year.pk}#muddat"
    action = request.POST.get("action", "save")
    now = timezone.now().replace(second=0, microsecond=0)
    if action == "start_now":
        year.review_starts_at = now
        if year.review_ends_at and year.review_ends_at <= now:
            year.review_ends_at = None
        year.save(update_fields=["review_starts_at", "review_ends_at"])
        messages.success(request, f"{year}: tasdiqlash hozirdan boshlandi. Tyutorlar endi tasdiqlay oladi, talabalar natijani ko‘radi.")
    elif action == "end_now":
        if not year.review_visible:
            messages.error(request, "Tasdiqlash hali boshlanmagan — yakunlab bo‘lmaydi.")
        else:
            year.review_ends_at = now
            year.save(update_fields=["review_ends_at"])
            messages.success(request, f"{year}: tasdiqlash yakunlandi. Qarorlarni endi o‘zgartirib bo‘lmaydi.")
    elif action == "clear":
        year.review_starts_at = year.review_ends_at = None
        year.save(update_fields=["review_starts_at", "review_ends_at"])
        messages.info(request, f"{year}: tasdiqlash muddati olib tashlandi. Talabalarga tasdiqlash belgilari yana ko‘rinmaydi.")
    else:
        form = ReviewPeriodForm(request.POST, instance=year)
        if not form.is_valid():
            for errs in form.errors.values():
                for e in errs:
                    messages.error(request, e)
            return redirect(back)
        form.save()
        state = {"not_set": "muddat olib tashlandi", "scheduled": "boshlanish vaqti belgilandi",
                 "open": "tasdiqlash ochiq", "closed": "muddat tugagan"}[year.review_state]
        messages.success(request, f"{year}: tasdiqlash muddati saqlandi — {state}.")
    return redirect(back)


# =====================================================================
#  Tezkor almashtirgich (faol / standart) — sahifani yangilamasdan
# =====================================================================
TOGGLES = {
    "year": (AcademicYear, {"is_active", "is_default"}),
    "direction": (Direction, {"is_active"}),
    "faculty": (Faculty, {"is_active"}),
    "tutor": (Tutor, {"is_active"}),
    "user": (User, {"is_active"}),
    "channel": (Channel, {"is_active"}),
}


@superuser_required
@require_POST
def toggle(request, kind, pk, field):
    model, fields = TOGGLES.get(kind, (None, ()))
    if field not in fields:
        return JsonResponse({"ok": False, "error": "Ruxsat etilmagan"}, status=400)
    obj = get_object_or_404(model, pk=pk)
    if kind == "user" and (obj.pk == request.user.pk or obj.is_superuser):
        return JsonResponse({"ok": False, "error": "Administrator hisobini bu yerdan o‘chirib bo‘lmaydi."}, status=400)
    value = request.POST.get("value")
    value = (not getattr(obj, field)) if value is None else value in ("1", "true", "on")
    if kind == "year" and field == "is_default" and not value:
        return JsonResponse({"ok": False, "error": "Boshqa yilni standart qiling — bittasi doim standart bo‘ladi."}, status=400)
    setattr(obj, field, value)
    obj.save()  # AcademicYear.save() boshqa yillarning "standart" belgisini olib tashlaydi
    if request.headers.get("x-requested-with") == "fetch":
        return JsonResponse({"ok": True, "value": value, "reload": kind == "year" and field == "is_default"})
    return redirect(request.POST.get("next") or "control:home")


# =====================================================================
#  O'quv yillari
# =====================================================================
@superuser_required
def years(request):
    rows = AcademicYear.objects.annotate(n=Count("entries"))
    return render(request, "control/years.html", {"section": "years", "rows": rows})


@superuser_required
def year_edit(request, pk=None):
    obj = get_object_or_404(AcademicYear, pk=pk) if pk else None
    return _edit(request, YearForm, obj, section="years", title="O‘quv yili", back=reverse("control:years"))


@superuser_required
def year_delete(request, pk):
    return _delete(request, get_object_or_404(AcademicYear, pk=pk), reverse("control:years"),
                   guard=lambda y: "Standart o‘quv yilini o‘chirib bo‘lmaydi." if y.is_default else None)


# =====================================================================
#  Yo'nalishlar
# =====================================================================
@superuser_required
def directions(request):
    rows = Direction.objects.annotate(n=Count("entries"))
    return render(request, "control/directions.html", {"section": "directions", "rows": rows})


@superuser_required
def direction_edit(request, pk=None):
    obj = get_object_or_404(Direction, pk=pk) if pk else None
    if obj is None and request.method == "GET":
        obj = Direction(order=(Direction.objects.aggregate(m=Max("order"))["m"] or 0) + 1)
    elif obj is None:
        obj = Direction()
    return _edit(request, DirectionForm, obj, section="directions", title="Yo‘nalish", back=reverse("control:directions"))


@superuser_required
def direction_delete(request, pk):
    return _delete(request, get_object_or_404(Direction, pk=pk), reverse("control:directions"))


@superuser_required
@require_POST
def direction_move(request, pk, step):
    """Yo'nalishni ro'yxatda yuqoriga/pastga surish (tartib raqamlari qayta beriladi)."""
    rows = list(Direction.objects.all())
    idx = next((i for i, d in enumerate(rows) if d.pk == pk), None)
    j = (idx or 0) + (-1 if step == "up" else 1)
    if idx is not None and 0 <= j < len(rows):
        rows[idx], rows[j] = rows[j], rows[idx]
        for i, d in enumerate(rows, 1):
            if d.order != i:
                d.order = i
                d.save(update_fields=["order"])
    if request.headers.get("x-requested-with") == "fetch":
        return JsonResponse({"ok": True})
    return redirect("control:directions")


# =====================================================================
#  Fakultetlar va dekan loginlari
# =====================================================================
@superuser_required
def faculties(request):
    rows = Faculty.objects.annotate(
        tutor_n=Count("tutors", distinct=True),
        tutor_login_n=Count("tutors", filter=Q(tutors__user__isnull=False), distinct=True),
        student_n=Count("students", filter=Q(students__role=User.Role.STUDENT, students__managed_faculty__isnull=True), distinct=True),
    )
    deans = {}
    for u in User.objects.filter(role=User.Role.DEAN, managed_faculty__isnull=False).order_by("-pk"):
        deans[u.managed_faculty_id] = u
    for f in rows:
        f.dean_user = deans.get(f.pk)
    return render(request, "control/faculties.html", {"section": "faculties", "rows": rows})


@superuser_required
def faculty_edit(request, pk=None):
    obj = get_object_or_404(Faculty, pk=pk) if pk else None
    return _edit(request, FacultyForm, obj, section="faculties", title="Fakultet", back=reverse("control:faculties"))


@superuser_required
def faculty_delete(request, pk):
    def guard(f):
        if f.students.exists() or f.tutors.exists():
            return f"“{f}” o‘chirilmadi: unda tyutor yoki foydalanuvchilar bor. O‘rniga “faol emas” qilib qo‘ying."
    return _delete(request, get_object_or_404(Faculty, pk=pk), reverse("control:faculties"), guard)


def _credentials_page(request, creds, back, title):
    return render(request, "control/credentials.html", {
        "section": "faculties" if creds and creds[0].role == "Dekan" else "tutors",
        "creds": creds, "back": back, "title": title,
        "login_url": request.build_absolute_uri(reverse("accounts:login")),
    })


def _xlsx(request, creds):
    data = credentials_xlsx(creds, request.build_absolute_uri(reverse("accounts:login")))
    resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="login-parollar_{timezone.localtime():%Y-%m-%d_%H%M}.xlsx"'
    return resp


@superuser_required
@require_POST
def faculty_account(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    cred = ensure_dean_account(faculty, reset=request.POST.get("reset") == "1")
    if not cred:
        messages.info(request, "Bu fakultet dekanining logini allaqachon bor. Parolni yangilash tugmasidan foydalaning.")
        return redirect("control:faculties")
    return _credentials_page(request, [cred], reverse("control:faculties"), "Dekan login-paroli")


@superuser_required
@require_POST
def deans_bulk(request):
    reset = request.POST.get("reset") == "1"
    creds = [c for c in (ensure_dean_account(f, reset=reset) for f in Faculty.objects.filter(is_active=True)) if c]
    if not creds:
        messages.info(request, "Hamma faol fakultetlarda dekan logini bor — yangi login yaratilmadi.")
        return redirect("control:faculties")
    return _xlsx(request, creds)


# =====================================================================
#  Tyutorlar va ularning loginlari
# =====================================================================
@superuser_required
def tutors(request):
    qs = (Tutor.objects.select_related("faculty", "user")
          .annotate(student_n=Count("students", filter=Q(students__role=User.Role.STUDENT), distinct=True))
          .order_by("faculty__order", "faculty__name", "last_name", "first_name"))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(last_name__icontains=q) | Q(first_name__icontains=q) | Q(phone__icontains=q) | Q(user__username__icontains=q))
    fac = request.GET.get("faculty")
    if fac:
        qs = qs.filter(faculty_id=fac)
    login = request.GET.get("login")
    if login == "yes":
        qs = qs.filter(user__isnull=False)
    elif login == "no":
        qs = qs.filter(user__isnull=True)
    page, params = _page(request, qs, 40)
    return render(request, "control/tutors.html", {
        "section": "tutors", "page": page, "params": params, "q": q,
        "faculties": Faculty.objects.all(), "without_login": Tutor.objects.filter(is_active=True, user__isnull=True).count(),
    })


@superuser_required
def tutor_edit(request, pk=None):
    obj = get_object_or_404(Tutor, pk=pk) if pk else None
    if obj is None:
        obj = Tutor(faculty_id=request.GET.get("faculty") or None)
    return _edit(request, TutorForm, obj, section="tutors", title="Tyutor", back=reverse("control:tutors"))


@superuser_required
def tutor_delete(request, pk):
    def guard(t):
        if t.students.exists():
            return f"“{t}” o‘chirilmadi: unga talabalar biriktirilgan. O‘rniga “faol emas” qilib qo‘ying."
    return _delete(request, get_object_or_404(Tutor, pk=pk), reverse("control:tutors"), guard)


@superuser_required
@require_POST
def tutor_account(request, pk):
    tutor = get_object_or_404(Tutor.objects.select_related("faculty", "user"), pk=pk)
    cred = ensure_tutor_account(tutor, reset=request.POST.get("reset") == "1")
    if not cred:
        messages.info(request, "Bu tyutorning logini allaqachon bor. Parolni yangilash tugmasidan foydalaning.")
        return redirect("control:tutors")
    return _credentials_page(request, [cred], reverse("control:tutors"), "Tyutor login-paroli")


@superuser_required
@require_POST
def tutors_bulk(request):
    qs = Tutor.objects.filter(is_active=True).select_related("faculty", "user")
    if request.POST.get("faculty"):
        qs = qs.filter(faculty_id=request.POST["faculty"])
    reset = request.POST.get("reset") == "1"
    creds = [c for c in (ensure_tutor_account(t, reset=reset) for t in qs) if c]
    if not creds:
        messages.info(request, "Hamma faol tyutorlarda login bor — yangi login yaratilmadi.")
        return redirect("control:tutors")
    return _xlsx(request, creds)


# =====================================================================
#  Foydalanuvchilar
# =====================================================================
@superuser_required
def users(request):
    qs = User.objects.select_related("faculty", "tutor", "managed_faculty").annotate(
        entry_n=Count("entries", distinct=True)).order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
                       | Q(phone__icontains=q) | Q(group__icontains=q))
    role = request.GET.get("role")
    if role == "admin":
        qs = qs.filter(Q(is_superuser=True) | Q(is_staff=True))
    elif role in User.Role.values:
        qs = qs.filter(role=role, is_superuser=False)
    if request.GET.get("faculty"):
        qs = qs.filter(Q(faculty_id=request.GET["faculty"]) | Q(managed_faculty_id=request.GET["faculty"]))
    if request.GET.get("active") == "0":
        qs = qs.filter(is_active=False)
    page, params = _page(request, qs, 40)
    counts = {r["role"]: r["n"] for r in User.objects.filter(is_superuser=False).values("role").annotate(n=Count("id"))}
    return render(request, "control/users.html", {
        "section": "users", "page": page, "params": params, "q": q, "roles": User.Role.choices,
        "faculties": Faculty.objects.all(), "counts": counts,
    })


@superuser_required
def user_edit(request, pk):
    obj = get_object_or_404(User, pk=pk)
    if obj.is_superuser:
        messages.error(request, "Administrator hisobini faqat Django admin orqali o‘zgartirish mumkin.")
        return redirect("control:users")
    return _edit(request, UserForm, obj, section="users", title="Foydalanuvchi", back=reverse("control:users"),
                 extra={"entry_n": obj.entries.count()})


@superuser_required
@require_POST
def user_password(request, pk):
    """Unutilgan parol: yangi vaqtinchalik parol beriladi, birinchi kirishda almashtirish so'raladi."""
    obj = get_object_or_404(User, pk=pk)
    if obj.is_superuser:
        messages.error(request, "Administrator parolini bu yerdan tiklab bo‘lmaydi.")
        return redirect("control:users")
    password = gen_password()
    obj.set_password(password)
    obj.must_change_password = True
    obj.save(update_fields=["password", "must_change_password"])
    cred = Credential(obj.get_role_display(), f"{obj.last_name} {obj.first_name}".strip() or obj.username,
                      (obj.managed_faculty or obj.faculty or "—").__str__(), obj.phone, obj.username, password,
                      "parol yangilandi")
    return _credentials_page(request, [cred], reverse("control:users"), "Yangi parol")


# =====================================================================
#  Telegram kanallar
# =====================================================================
@superuser_required
def channels(request):
    return render(request, "control/channels.html", {
        "section": "channels", "rows": Channel.objects.all(), "token_set": bool(settings.TELEGRAM_BOT_TOKEN),
    })


@superuser_required
def channel_edit(request, pk=None):
    obj = get_object_or_404(Channel, pk=pk) if pk else None
    return _edit(request, ChannelForm, obj, section="channels", title="Telegram kanal", back=reverse("control:channels"))


@superuser_required
def channel_delete(request, pk):
    return _delete(request, get_object_or_404(Channel, pk=pk), reverse("control:channels"))


@superuser_required
@require_POST
def channels_check(request):
    """Bot har bir faol kanalda admin ekanini tekshiradi."""
    from tg.services import TelegramError, api

    try:
        me = api("getMe")
    except TelegramError as exc:
        messages.error(request, f"Bot bilan aloqa yo‘q: {exc}")
        return redirect("control:channels")
    for ch in Channel.objects.filter(is_active=True):
        try:
            res = api("getChatMember", chat_id=ch.chat_id, user_id=me["id"])
            if res.get("status") == "administrator":
                messages.success(request, f"{ch.title}: bot admin ✅")
            else:
                messages.warning(request, f"{ch.title}: bot admin emas — obunani tekshira olmaydi")
        except TelegramError as exc:
            messages.error(request, f"{ch.title}: {exc}")
    return redirect("control:channels")
