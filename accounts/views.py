import json

from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, RegisterForm, StyledPasswordChangeForm
from .models import Tutor


def tutors_map():
    """{faculty_id: [{id, name}, ...]} — JS orqali tyutorlarni filtrlash uchun."""
    data = {}
    for t in Tutor.objects.filter(is_active=True, faculty__is_active=True).order_by("last_name", "first_name"):
        data.setdefault(str(t.faculty_id), []).append({"id": t.id, "name": str(t)})
    # "<" belgisini qochiramiz: <script> ichida xavfsiz bo‘lishi uchun
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def register(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Xush kelibsiz, {user.first_name}! Ro‘yxatdan muvaffaqiyatli o‘tdingiz.")
        return redirect("core:dashboard")
    return render(request, "accounts/register.html", {"form": form, "tutors_json": tutors_map()})


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


@require_POST
def logout_view(request):
    from django.contrib.auth import logout

    logout(request)
    return redirect("core:home")


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    pwd_form = StyledPasswordChangeForm(request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Profil ma’lumotlari saqlandi.")
            return redirect("accounts:profile")
        labels = ", ".join(str(form.fields[f].label) for f in form.errors if f in form.fields)
        messages.error(request, f"Saqlanmadi. Quyidagi maydonlarni tekshiring: {labels}." if labels else "Saqlanmadi. Xatolarni tekshiring.")
    return render(
        request,
        "accounts/profile.html",
        {"form": form, "pwd_form": pwd_form, "tutors_json": tutors_map()},
    )


@login_required
@require_POST
def change_password(request):
    pwd_form = StyledPasswordChangeForm(request.user, request.POST)
    if pwd_form.is_valid():
        user = pwd_form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Parol muvaffaqiyatli o‘zgartirildi.")
        return redirect("accounts:profile")
    form = ProfileForm(instance=request.user)
    messages.error(request, "Parolni o‘zgartirib bo‘lmadi. Xatolarni tekshiring.")
    return render(
        request,
        "accounts/profile.html",
        {"form": form, "pwd_form": pwd_form, "tutors_json": tutors_map(), "open_pwd": True},
    )
