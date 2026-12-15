from django.urls import path

from . import views as v

app_name = "control"

urlpatterns = [
    path("", v.home, name="home"),
    path("muddat/<int:pk>/", v.period, name="period"),
    path("almashtirish/<str:kind>/<int:pk>/<str:field>/", v.toggle, name="toggle"),
    path("yillar/", v.years, name="years"),
    path("yillar/yangi/", v.year_edit, name="year_add"),
    path("yillar/<int:pk>/", v.year_edit, name="year_edit"),
    path("yillar/<int:pk>/ochirish/", v.year_delete, name="year_delete"),
    path("yonalishlar/", v.directions, name="directions"),
    path("yonalishlar/yangi/", v.direction_edit, name="direction_add"),
    path("yonalishlar/<int:pk>/", v.direction_edit, name="direction_edit"),
    path("yonalishlar/<int:pk>/ochirish/", v.direction_delete, name="direction_delete"),
    path("yonalishlar/<int:pk>/<str:step>/", v.direction_move, name="direction_move"),
    path("fakultetlar/", v.faculties, name="faculties"),
    path("fakultetlar/yangi/", v.faculty_edit, name="faculty_add"),
    path("fakultetlar/<int:pk>/", v.faculty_edit, name="faculty_edit"),
    path("fakultetlar/<int:pk>/ochirish/", v.faculty_delete, name="faculty_delete"),
    path("fakultetlar/<int:pk>/dekan-login/", v.faculty_account, name="faculty_account"),
    path("fakultetlar/dekan-loginlari/", v.deans_bulk, name="deans_bulk"),
    path("tyutorlar/", v.tutors, name="tutors"),
    path("tyutorlar/yangi/", v.tutor_edit, name="tutor_add"),
    path("tyutorlar/<int:pk>/", v.tutor_edit, name="tutor_edit"),
    path("tyutorlar/<int:pk>/ochirish/", v.tutor_delete, name="tutor_delete"),
    path("tyutorlar/<int:pk>/login/", v.tutor_account, name="tutor_account"),
    path("tyutorlar/loginlar/", v.tutors_bulk, name="tutors_bulk"),
    path("foydalanuvchilar/", v.users, name="users"),
    path("foydalanuvchilar/<int:pk>/", v.user_edit, name="user_edit"),
    path("foydalanuvchilar/<int:pk>/parol/", v.user_password, name="user_password"),
    path("kanallar/", v.channels, name="channels"),
    path("kanallar/yangi/", v.channel_edit, name="channel_add"),
    path("kanallar/<int:pk>/", v.channel_edit, name="channel_edit"),
    path("kanallar/<int:pk>/ochirish/", v.channel_delete, name="channel_delete"),
    path("kanallar/tekshirish/", v.channels_check, name="channels_check"),
]
