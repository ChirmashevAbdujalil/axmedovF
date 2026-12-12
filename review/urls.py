from django.urls import path

from . import views

app_name = "review"

urlpatterns = [
    path("tekshiruv/", views.home, name="home"),
    path("tekshiruv/talaba/<int:user_id>/", views.student, name="student"),
    path("tekshiruv/talaba/<int:user_id>/hammasini-tasdiqlash/", views.approve_all, name="approve_all"),
    path("tekshiruv/talaba/<int:user_id>/yuklash.<str:fmt>", views.student_download, name="download"),
    path("tekshiruv/sahifa/<int:pk>/qaror/", views.decide, name="decide"),
    path("tekshirish/", views.verify, name="verify"),
    path("tekshirish/<str:code>/", views.verify, name="verify_code"),
]
