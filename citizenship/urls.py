from django.urls import path

from citizenship import views

app_name = "citizenship"

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("enbina/", views.login_view, name="login"),
    path("usbina/", views.logout_view, name="logout"),
    path("ufafiki/", views.register_view, name="register"),
    path("klauruna/", views.password_change_view, name="password_change"),
]
