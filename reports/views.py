import json
import re
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.core.files.base import ContentFile
from django.db.models import Count, F
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from tg.decorators import subscription_required

from .docgen import PdfError, _image_layout, _image_size_cm, build_docx, fits_one_page
from .pdfgen import build_pdf
from .forms import EntryForm, process_upload
from .models import AcademicYear, Direction, Entry, EntryImage

MAX_IMAGES = settings.REPORT_MAX_IMAGES


def protected(view):
    return login_required(subscription_required(view))


def current_year(request):
    """URL (?year=) -> sessiya -> standart -> eng oxirgi faol o'quv yili."""
    years = AcademicYear.objects.all()
    year_id = request.GET.get("year") or request.session.get("year_id")
    year = years.filter(pk=year_id).first() if year_id and str(year_id).isdigit() else None
    year = year or years.filter(is_default=True).first() or years.filter(is_active=True).first() or years.first()
    if year:
        request.session["year_id"] = year.pk
    return year


@protected
def index(request):
    year = current_year(request)
    counts = {}
    if year:
        rows = (
            Entry.objects.filter(user=request.user, year=year)
            .values("direction_id")
            .annotate(n=Count("id"))
        )
        counts = {r["direction_id"]: r["n"] for r in rows}
    directions = list(Direction.objects.filter(is_active=True))
    # Faol bo'lmagan, lekin hujjati bor yo'nalishlar ham ko'rinsin
    extra = Direction.objects.filter(is_active=False, pk__in=counts.keys())
    directions += list(extra)
    for d in directions:
        d.count = counts.get(d.id, 0)
    total = sum(counts.values())
    return render(
        request,
        "reports/index.html",
        {
            "year": year,
            "years": AcademicYear.objects.all(),
            "directions": directions,
            "total": total,
            "filled": sum(1 for d in directions if d.count),
        },
    )


@protected
def direction_detail(request, year_id, direction_id):
    year = get_object_or_404(AcademicYear, pk=year_id)
    direction = get_object_or_404(Direction, pk=direction_id)
    entries = (
        Entry.objects.filter(user=request.user, year=year, direction=direction)
        .prefetch_related("images")
        .order_by("position", "created_at", "id")
    )
    return render(
        request,
        "reports/direction.html",
        {"year": year, "direction": direction, "entries": entries},
    )


def _save_images(entry, images, start_order):
    for i, content in enumerate(images):
        EntryImage.objects.create(entry=entry, image=content, order=start_order + i)


def _warn_if_long(request, entry):
    if not fits_one_page(entry, entry.images.count()):
        messages.warning(
            request,
            "Matn uzun va rasmlar ko‘p — bu tadbir 1 sahifaga sig‘masligi mumkin. "
            "Matnni biroz qisqartirish yoki rasmlar sonini kamaytirish tavsiya etiladi.",
        )


def _validate_images(form, files, existing=0):
    if existing + len(files) > MAX_IMAGES:
        form.add_error(None, f"Rasmlar soni {MAX_IMAGES} tadan oshmasligi kerak (hozir {existing + len(files)} ta).")
        return []
    processed = []  # tekshirilgan va siqilgan rasmlar
    for f in files:
        try:
            processed.append(process_upload(f))
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
    return processed


@protected
def entry_create(request):
    initial = {"year": current_year(request)}
    if request.GET.get("direction", "").isdigit():
        initial["direction"] = request.GET["direction"]
    form = EntryForm(request.POST or None, initial=initial)
    if request.method == "POST":
        files = request.FILES.getlist("images")
        valid = form.is_valid()
        files = _validate_images(form, files)
        if valid and not form.errors:
            with transaction.atomic():
                entry = form.save(commit=False)
                entry.user = request.user
                entry.move_to_end()  # umumiy hujjat davomiga, yangi sahifa
                entry.save()
                _save_images(entry, files, 0)
            count = Entry.objects.filter(user=request.user, year=entry.year, direction=entry.direction).count()
            messages.success(
                request,
                f"Hujjat qo‘shildi! “{entry.direction.name}” umumiy hujjatida endi {count} ta sahifa bor.",
            )
            _warn_if_long(request, entry)
            return redirect("reports:direction", entry.year_id, entry.direction_id)
    return render(request, "reports/entry_form.html", {"form": form, "max_images": MAX_IMAGES})


@protected
def entry_edit(request, pk):
    entry = get_object_or_404(Entry, pk=pk, user=request.user)
    old_group = (entry.year_id, entry.direction_id)
    form = EntryForm(request.POST or None, instance=entry)
    if request.method == "POST":
        remove_ids = {int(x) for x in request.POST.getlist("remove_images") if x.isdigit()}
        keep = entry.images.exclude(pk__in=remove_ids)
        files = request.FILES.getlist("images")
        valid = form.is_valid()
        files = _validate_images(form, files, existing=keep.count())
        if valid and not form.errors:
            with transaction.atomic():
                entry = form.save(commit=False)
                if (entry.year_id, entry.direction_id) != old_group:
                    entry.move_to_end()  # boshqa yo'nalishga o'tsa — o'sha hujjat oxiriga
                entry.save()
                for img in entry.images.filter(pk__in=remove_ids):
                    img.delete()
                last = keep.order_by("-order").first()
                _save_images(entry, files, (last.order + 1) if last else 0)
            messages.success(request, "Hujjat yangilandi.")
            _warn_if_long(request, entry)
            return redirect("reports:direction", entry.year_id, entry.direction_id)
    return render(
        request,
        "reports/entry_form.html",
        {"form": form, "entry": entry, "max_images": MAX_IMAGES},
    )


@protected
@require_POST
def entry_delete(request, pk):
    entry = get_object_or_404(Entry, pk=pk, user=request.user)
    year_id, direction_id = entry.year_id, entry.direction_id
    entry.delete()
    messages.info(request, "Hujjat o‘chirildi.")
    return redirect("reports:direction", year_id, direction_id)


@protected
@require_POST
def reorder(request, year_id, direction_id):
    """Sahifalar yangi tartibi: {"ids": [5, 2, 9, ...]} — talabaning shu guruhdagi barcha sahifalari."""
    try:
        ids = [int(x) for x in json.loads(request.body.decode("utf-8")).get("ids", [])]
    except (ValueError, TypeError, AttributeError):
        return JsonResponse({"ok": False, "error": "Noto‘g‘ri so‘rov"}, status=400)
    group = Entry.objects.filter(user=request.user, year_id=year_id, direction_id=direction_id)
    if sorted(ids) != sorted(group.values_list("id", flat=True)):
        return JsonResponse({"ok": False, "error": "Ro‘yxat eskirgan — sahifani yangilang"}, status=409)
    with transaction.atomic():
        for pos, pk in enumerate(ids, start=1):
            group.filter(pk=pk).update(position=pos)
    return JsonResponse({"ok": True})


@protected
@require_POST
def entry_duplicate(request, pk):
    """Sahifadan nusxa: matn va rasmlar bilan, asl sahifadan keyin qo'yiladi."""
    src = get_object_or_404(Entry, pk=pk, user=request.user)
    with transaction.atomic():
        src.siblings().filter(position__gt=src.position).update(position=F("position") + 1)
        images = list(src.images.all())
        copy = Entry.objects.get(pk=src.pk)
        copy.pk = None
        copy.title = (src.title + " (nusxa)")[:400]
        copy.position = src.position + 1
        copy.save()
        for im in images:
            try:
                with im.image.open("rb") as fh:
                    EntryImage.objects.create(entry=copy, image=ContentFile(fh.read(), name="img.jpg"), order=im.order)
            except (FileNotFoundError, OSError):
                continue  # diskdan yo'qolgan rasm nusxa olishni to'xtatmasin
    messages.success(request, "Nusxa yaratildi — uni tahrirlab, yangi tadbir ma’lumotlarini kiriting.")
    return redirect(reverse("reports:direction", args=[src.year_id, src.direction_id]) + f"#e{copy.pk}")


def _filename(*parts):
    raw = "_".join(p for p in parts if p)
    safe = re.sub(r"[^\w\-]+", "_", raw, flags=re.UNICODE).strip("_")
    return safe[:120] or "hujjat"


def _document_entries(request, year_id, direction_id):
    """Umumiy hujjat sahifalari: direction_id=0 bo'lsa — barcha yo'nalishlar bitta hujjatda."""
    year = get_object_or_404(AcademicYear, pk=year_id)
    qs = (
        Entry.objects.filter(user=request.user, year=year)
        .select_related("direction", "user__faculty", "user__tutor")
        .prefetch_related("images")
    )
    if direction_id:
        direction = get_object_or_404(Direction, pk=direction_id)
        return year, direction, direction.name, qs.filter(direction=direction).order_by("position", "created_at", "id")
    qs = qs.order_by("direction__order", "direction__name", "position", "created_at", "id")
    return year, None, "Barcha_yonalishlar", qs


@protected
def preview(request, year_id, direction_id):
    """Hujjatni yuklab olmasdan, A4 sahifalar ko'rinishida brauzerda ko'rish."""
    year, direction, label, qs = _document_entries(request, year_id, direction_id)
    pages = []
    for e in qs:
        imgs = [im for im in e.images.all() if im.image]
        rows = []
        if imgs:
            layout, max_w = _image_layout(len(imgs))
            w, h = _image_size_cm(e, layout, max_w)
            start = 0
            for n in layout:
                rows.append(imgs[start:start + n])
                start += n
        else:
            w = h = 0
        pages.append({
            "entry": e,
            "paragraphs": [x.strip() for x in e.summary.replace("\r", "").split("\n") if x.strip()],
            "rows": rows,
            "img_w": f"{w:.2f}",
            "img_h": f"{h:.2f}",
            "fits": fits_one_page(e, len(imgs)),
        })
    return render(
        request,
        "reports/preview.html",
        {"year": year, "direction": direction, "direction_id": direction_id, "pages": pages, "u": request.user},
    )


@protected
def download(request, year_id, direction_id, fmt):
    year, direction, label, qs = _document_entries(request, year_id, direction_id)
    if not qs.exists():
        messages.warning(request, "Yuklab olish uchun hali hujjat yo‘q.")
        return redirect("reports:index")
    if not request.user.profile_complete:
        messages.warning(
            request,
            "Diqqat: profilingiz to‘liq emas — imzo qismidagi ba’zi ma’lumotlar bo‘sh chiqadi.",
        )

    title = f"{label} — {year.name}"
    name = _filename(request.user.last_name, request.user.first_name, label, year.name)
    if fmt == "pdf":
        try:
            data = build_pdf(qs, title=title)
        except PdfError as exc:
            messages.error(request, f"{exc}. Word formatda yuklab oling.")
            return redirect(request.META.get("HTTP_REFERER") or reverse("reports:index"))
        ctype, ext = "application/pdf", "pdf"
    else:
        data = build_docx(qs, core_title=title)
        ctype, ext = "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    resp = HttpResponse(data, content_type=ctype)
    resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}.{ext}"
    return resp
