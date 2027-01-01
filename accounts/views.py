import logging
import time

from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .emails import send_verification_email, user_from_token
from .forms import LoginForm, RegisterForm, OwnerRegisterForm
from .models import User

logger = logging.getLogger(__name__)

PENDING_SESSION_KEY = "pending_verification_user_id"
LAST_SENT_SESSION_KEY = "verification_last_sent"
RESEND_COOLDOWN_SECONDS = 60


def _mask_email(email):
    name, _, domain = email.partition("@")
    return f"{name[:2]}***@{domain}"


def _send_verification(request, user):
    """ایمیل تأیید می‌فرستد و کاربر را برای صفحه‌ی «بررسی ایمیل» در Session نگه می‌دارد."""
    request.session[PENDING_SESSION_KEY] = user.pk
    sent = send_verification_email(request, user)
    if sent:
        request.session[LAST_SENT_SESSION_KEY] = time.time()
    return sent


def _pending_user(request):
    user_id = request.session.get(PENDING_SESSION_KEY)
    if not user_id:
        return None
    return User.objects.filter(pk=user_id, is_email_verified=False).first()

def _home_for(user):
    """صفحه‌ی پیش‌فرض بعد از ورود، بر اساس نقش کاربر."""
    if user.role == User.Role.OWNER:
        return "restaurants:restaurant_owner_list"
    return "restaurants:restaurant_list"


def _safe_next(request):
    """آدرس next را فقط در صورتی برمی‌گرداند که امن (داخل همین سایت) باشد."""
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(
        nxt,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return nxt
    return None


def _register(request, *, owner):
    """منطق مشترک ثبت‌نام. owner=True یعنی ثبت‌نام صاحب رستوران."""
    form_class = OwnerRegisterForm if owner else RegisterForm

    if request.method == "POST":
        form = form_class(request.POST)

        if form.is_valid():
            user = form.save()
            logger.info(
                "New %s registered: %r (id=%s)",
                "owner" if owner else "customer", user.username, user.pk,
            )
            if not _send_verification(request, user):
                messages.error(
                    request,
                    "ارسال ایمیل تأیید با مشکل روبه‌رو شد. چند لحظه‌ی دیگر دوباره تلاش کنید.",
                )
            return redirect("accounts:verify_sent")
        logger.info(
            "Registration failed for %r (owner page: %s): invalid fields %s",
            request.POST.get("username", ""), owner, ",".join(form.errors),
        )
    else:
        form = form_class()

    return render(request, "accounts/register.html", {
        "form": form,
        "owner": owner,
    })


def register_view(request):
    return _register(request, owner=False)


def owner_register_view(request):
    return _register(request, owner=True)

def _login(request, *, owner):
    """منطق مشترک ورود. owner=True یعنی صفحه‌ی ورود صاحب رستوران."""
    error = None

    if request.method == "POST":
        form = LoginForm(request.POST)

        if not form.is_valid():
            error = next(iter(form.errors.values()))[0]
        else:
            username = form.cleaned_data["username"]
            user = authenticate(
                request,
                username=username,
                password=form.cleaned_data["password"],
            )

            if user is None:
                logger.warning(
                    "Failed login for %r (owner login page: %s)", username, owner
                )
                error = "نام کاربری یا رمز عبور اشتباه است."
            else:
                is_owner = user.role == User.Role.OWNER

                # نقش فقط بعد از درست بودن رمز بررسی می‌شود، پس چیزی لو نمی‌رود.
                if owner and not is_owner:
                    logger.warning(
                        "Customer %r tried the owner login page", user.username
                    )
                    error = "این حساب، حساب صاحب رستوران نیست. از صفحه‌ی ورود مشتریان وارد شوید."
                elif not owner and is_owner:
                    logger.warning(
                        "Owner %r tried the customer login page", user.username
                    )
                    error = "این حساب متعلق به صاحب رستوران است. از «ورود صاحب رستوران» وارد شوید."
                elif not user.is_email_verified:
                    logger.info(
                        "Login blocked for %r: email not verified", user.username
                    )
                    request.session[PENDING_SESSION_KEY] = user.pk
                    return redirect("accounts:verify_sent")
                else:
                    auth_login(request, user)
                    logger.info(
                        "User %r logged in (role=%s)", user.username, user.role
                    )
                    return redirect(_safe_next(request) or _home_for(user))

    return render(request, "accounts/login.html", {
        "error": error,
        "owner": owner,
        "next": _safe_next(request) or "",
    })


def login_view(request):
    return _login(request, owner=False)


def owner_login_view(request):
    return _login(request, owner=True)


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        logger.info("User %r logged out", request.user.username)
    logout(request)
    return redirect("restaurants:restaurant_list")

def verify_sent_view(request):
    """صفحه‌ی «ایمیل خود را بررسی کنید»؛ فقط برای کاربری که منتظر تأیید است."""
    user = _pending_user(request)
    if user is None:
        return redirect("accounts:login")

    return render(request, "accounts/verify_sent.html", {
        "masked_email": _mask_email(user.email),
    })


@require_POST
def resend_verification_view(request):
    user = _pending_user(request)
    if user is None:
        return redirect("accounts:login")

    elapsed = time.time() - request.session.get(LAST_SENT_SESSION_KEY, 0)
    if elapsed < RESEND_COOLDOWN_SECONDS:
        wait = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1
        messages.warning(request, f"لطفاً {wait} ثانیه‌ی دیگر دوباره تلاش کنید.")
    elif _send_verification(request, user):
        messages.success(request, "ایمیل تأیید دوباره ارسال شد.")
    else:
        messages.error(request, "ارسال ایمیل با مشکل روبه‌رو شد.")

    return redirect("accounts:verify_sent")


def verify_email_view(request, token):
    user = user_from_token(token)

    if user is None:
        logger.warning("Invalid or expired email verification token used")
        return render(
            request, "accounts/verify_result.html", {"success": False}, status=400
        )

    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        logger.info("User %r verified their email", user.username)

    request.session.pop(PENDING_SESSION_KEY, None)
    login_url = (
        "accounts:owner_login" if user.role == User.Role.OWNER else "accounts:login"
    )
    return render(request, "accounts/verify_result.html", {
        "success": True,
        "login_url": login_url,
    })