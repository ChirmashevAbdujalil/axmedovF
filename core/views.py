from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render

from reports.models import AcademicYear, Direction, Entry
from tg.services import subscription_state


def home(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    return render(request, "core/home.html", {"directions": Direction.objects.filter(is_active=True)[:8]})


@login_required
def dashboard(request):
    user = request.user
    state = subscription_state(user)
    year = AcademicYear.objects.filter(is_default=True).first() or AcademicYear.objects.filter(is_active=True).first()
    entries = Entry.objects.filter(user=user)
    if year:
        entries = entries.filter(year=year)
    by_dir = dict(entries.values_list("direction_id").annotate(n=Count("id")))
    directions = list(Direction.objects.filter(is_active=True))
    for d in directions:
        d.count = by_dir.get(d.id, 0)
    total_dirs = len(directions) or 1
    filled = sum(1 for d in directions if d.count)
    checklist = [
        ("Profil to‘ldirilgan", user.profile_complete, "accounts:profile"),
        ("Profil rasmi qo‘yilgan", bool(user.avatar), "accounts:profile"),
        ("Telegram kanallarga a’zolik tasdiqlangan", state["allowed"], "tg:gate"),
        ("Kamida bitta hujjat qo‘shilgan", entries.exists(), "reports:create"),
    ]
    return render(
        request,
        "core/dashboard.html",
        {
            "state": state,
            "year": year,
            "directions": directions,
            "total_entries": entries.count(),
            "total_images": sum(e.images.count() for e in entries.prefetch_related("images")),
            "filled": filled,
            "progress": round(filled * 100 / total_dirs),
            "recent": entries.select_related("direction").order_by("-created_at")[:5],
            "checklist": checklist,
            "checklist_done": sum(1 for c in checklist if c[1]),
        },
    )
