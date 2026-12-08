from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.index, name="index"),
    path("yangi/", views.entry_create, name="create"),
    path("<int:pk>/tahrirlash/", views.entry_edit, name="edit"),
    path("<int:pk>/ochirish/", views.entry_delete, name="delete"),
    path("<int:pk>/nusxa/", views.entry_duplicate, name="duplicate"),
    path("<int:year_id>/<int:direction_id>/tartib/", views.reorder, name="reorder"),
    path("<int:year_id>/<int:direction_id>/korish/", views.preview, name="preview"),
    path("<int:year_id>/<int:direction_id>/", views.direction_detail, name="direction"),
    path("<int:year_id>/<int:direction_id>/yuklash.<str:fmt>", views.download, name="download"),
]
