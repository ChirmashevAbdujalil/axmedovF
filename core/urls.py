from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("kabinet/", views.dashboard, name="dashboard"),
]
