from django.shortcuts import redirect
from django.urls import reverse

ALLOWED_PREFIXES = ("/static/", "/media/", "/sw.js", "/manifest.webmanifest", "/offline/", "/tekshirish/", "/telegram/webhook/")


class ForcePasswordChangeMiddleware:
    """Admin bergan vaqtinchalik parol bilan kirgan foydalanuvchi avval o'z parolini o'rnatadi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and getattr(user, "must_change_password", False):
            path = request.path
            allowed = (reverse("accounts:change_password"), reverse("accounts:logout"))
            if path not in allowed and not path.startswith(ALLOWED_PREFIXES):
                return redirect("accounts:change_password")
        return self.get_response(request)
