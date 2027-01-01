from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.register_view, name="register"),
    path("owner/register/", views.owner_register_view, name="owner_register"),
    path("login/", views.login_view, name="login"),
    path("owner/login/", views.owner_login_view, name="owner_login"),
    path("logout/", views.logout_view, name="logout"),
    path("verify/sent/", views.verify_sent_view, name="verify_sent"),
    path("verify/resend/", views.resend_verification_view, name="resend_verification"),
    path("verify/<str:token>/", views.verify_email_view, name="verify_email"),
]
