import json

from django.conf import settings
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
    if not user.is_student:
        # Bosh admin — boshqaruv paneliga; tyutor va dekan — tekshiruv paneliga
        if user.is_superuser:
            return redirect("control:home")
        if user.is_reviewer_area:
            return redirect("review:home")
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
            "review": (
                {r["status"]: r["n"] for r in entries.values("status").annotate(n=Count("id"))}
                if year and year.review_visible else None
            ),
        },
    )


# ---------------- PWA: telefonga ilova sifatida o'rnatish ----------------
def _static_version():
    """Statik fayllar o'zgarsa service worker keshi yangilanadi."""
    import hashlib

    from core.templatetags.assets import file_version

    h = hashlib.md5("".join(file_version(rel) for rel in PWA_PRECACHE).encode())
    return h.hexdigest()[:10]


PWA_PRECACHE = [
    "css/app.css", "js/app.js",
    "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png", "icons/favicon-64.png",
]


def manifest(request):
    from django.http import JsonResponse
    from django.templatetags.static import static
    from django.urls import reverse

    data = {
        "id": "/",
        "name": f"{settings.SITE_NAME} — Ijtimoiy faollik indeksi",
        "short_name": settings.SITE_NAME.split(".")[0][:15],
        "description": "Ijtimoiy faollik indeksi tanloviga hujjatlarni bepul shakllantirish platformasi.",
        "lang": "uz",
        "start_url": reverse("core:dashboard") + "?source=pwa",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#f4f6fb",
        "theme_color": "#4f46e5",
        "categories": ["education", "productivity"],
        "icons": [
            {"src": static("icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("icons/maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [
            {"name": "Hujjat qo‘shish", "url": reverse("reports:create"),
             "icons": [{"src": static("icons/icon-192.png"), "sizes": "192x192"}]},
            {"name": "Hujjatlarim", "url": reverse("reports:index"),
             "icons": [{"src": static("icons/icon-192.png"), "sizes": "192x192"}]},
        ],
    }
    resp = JsonResponse(data, json_dumps_params={"ensure_ascii": False, "indent": 1})
    resp["Content-Type"] = "application/manifest+json; charset=utf-8"
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


def service_worker(request):
    from django.templatetags.static import static

    from core.templatetags.assets import versioned

    resp = render(request, "core/sw.js", {
        "version": _static_version(),
        "precache_json": json.dumps([versioned(p) for p in PWA_PRECACHE]),
        "offline_url": "/offline/",
        "static_prefix": static(""),
    }, content_type="application/javascript; charset=utf-8")
    resp["Cache-Control"] = "no-cache"
    resp["Service-Worker-Allowed"] = "/"
    return resp


def offline(request):
    return render(request, "core/offline.html")
