import logging

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.urls import reverse

from .models import User

logger = logging.getLogger("accounts.emails")

TOKEN_SALT = "accounts.email-verification"
TOKEN_MAX_AGE = 60 * 60 * 24  # ۲۴ ساعت


def make_token(user):
    """توکن امضاشده شامل شناسه و ایمیل کاربر (با عوض شدن ایمیل، باطل می‌شود)."""
    return signing.dumps({"uid": user.pk, "email": user.email}, salt=TOKEN_SALT)


def user_from_token(token):
    """کاربر مربوط به توکن معتبر را برمی‌گرداند؛ برای توکن نامعتبر یا منقضی None."""
    try:
        data = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
    except signing.BadSignature:  # شامل SignatureExpired
        return None
    return User.objects.filter(pk=data.get("uid"), email=data.get("email")).first()


def send_verification_email(request, user):
    """ایمیل تأیید می‌فرستد. اگر ارسال موفق نباشد False برمی‌گرداند (خطا لاگ می‌شود)."""
    link = request.build_absolute_uri(
        reverse("accounts:verify_email", args=[make_token(user)])
    )
    message = (
        f"سلام {user.username}،\n\n"
        "برای فعال‌سازی حساب خود در لقمه روی لینک زیر کلیک کنید:\n"
        f"{link}\n\n"
        "این لینک تا ۲۴ ساعت معتبر است. "
        "اگر شما ثبت‌نام نکرده‌اید، این ایمیل را نادیده بگیرید."
    )
    try:
        send_mail(
            "تأیید ایمیل حساب لقمه",
            message,
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Failed to send verification email to user %r", user.username)
        return False

    logger.info("Verification email sent to user %r", user.username)
    if settings.DEBUG:
        # فقط در حالت توسعه: برای تست آسان (متن ایمیل در کنسول ممکن است رمزگذاری شود)
        logger.debug("Verification link for %r: %s", user.username, link)
    return True