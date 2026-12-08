from functools import wraps
from urllib.parse import urlencode

from django.shortcuts import redirect
from django.urls import reverse

from .services import subscription_state


def subscription_required(view):
    """Hujjatlar bo'limini faqat barcha kanallarga a'zo foydalanuvchiga ochadi."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        state = subscription_state(request.user)
        if not state["allowed"]:
            return redirect(reverse("tg:gate") + "?" + urlencode({"next": request.get_full_path()}))
        request.subscription = state
        return view(request, *args, **kwargs)

    return wrapper
