"""Statik fayl manziliga uning mazmunidan olingan versiya qo'shadi: /static/css/app.css?v=1a2b3c4d.

Fayl o'zgarsa manzil ham o'zgaradi — brauzer va service worker eski CSS/JS'ni keshdan bermaydi.
"""
import hashlib
import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()
_cache = {}


def file_version(path):
    full = finders.find(path)
    if not full:
        return ""
    if isinstance(full, (list, tuple)):
        full = full[0]
    mtime = os.stat(full).st_mtime_ns
    hit = _cache.get(full)
    if hit and hit[0] == mtime:
        return hit[1]
    with open(full, "rb") as fh:
        ver = hashlib.md5(fh.read()).hexdigest()[:10]
    _cache[full] = (mtime, ver)
    return ver


def versioned(path):
    ver = file_version(path)
    url = static(path)
    return f"{url}?v={ver}" if ver else url


@register.simple_tag
def static_v(path):
    return versioned(path)
