from django.urls import path

from . import views

app_name = "tg"

urlpatterns = [
    path("", views.gate, name="gate"),
    path("status/", views.status, name="status"),
    path("unlink/", views.unlink, name="unlink"),
    path("webhook/<str:secret>/", views.webhook, name="webhook"),
]
