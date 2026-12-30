from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.register_view, name="register"),
    path("owner/register/", views.owner_register_view, name="owner_register"),
    path("login/", views.login_view, name="login"),
    path("owner/login/", views.owner_login_view, name="owner_login"),
    path("logout/", views.logout_view, name="logout"),
]
