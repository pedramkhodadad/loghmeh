import logging

from django.contrib.auth import authenticate, login as auth_login, logout
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegisterForm , OwnerRegisterForm
from .models import User

logger = logging.getLogger(__name__)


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
            auth_login(request, user)
            logger.info(
                "New %s registered: %r (id=%s)",
                "owner" if owner else "customer", user.username, user.pk,
            )
            return redirect(_safe_next(request) or _home_for(user))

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
