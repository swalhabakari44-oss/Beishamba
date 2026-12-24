
from django.urls import path
from . import views

urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("marketplace/", views.home, name="home"),
    path("transport/", views.transport_list, name="transport"),
    path(
        "transporter/register/",
        views.transporter_register,
        name="transporter_register"
    ),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("logout/", views.logout_view, name="logout"),
]
