from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Ijtimoiy faollik indeksi — boshqaruv paneli"
admin.site.site_title = "IjtimoiyFaollik admin"
admin.site.index_title = "Boshqaruv"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("telegram/", include("tg.urls")),
    path("hujjatlar/", include("reports.urls")),
    path("statistika/", include("stats.urls")),
    path("boshqaruv/", include("control.urls")),
    path("", include("review.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:
    # Nginx bo'lmagan oddiy hostinglar uchun: media fayllarni Django o'zi beradi
    from django.urls import re_path
    from django.views.static import serve

    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]
