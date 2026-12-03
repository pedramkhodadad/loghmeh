from django.contrib.auth import authenticate, login as auth_login, logout
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import User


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


def register_view(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            return redirect(_safe_next(request) or _home_for(user))
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


def _login(request, *, owner):
    """منطق مشترک ورود. owner=True یعنی صفحه‌ی ورود صاحب رستوران."""
    error = None

    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("username"),
            password=request.POST.get("password"),
        )

        if user is None:
            error = "نام کاربری یا رمز عبور اشتباه است."
        else:
            is_owner = user.role == User.Role.OWNER

            # نقش فقط بعد از درست بودن رمز بررسی می‌شود، پس چیزی لو نمی‌رود.
            if owner and not is_owner:
                error = "این حساب، حساب صاحب رستوران نیست. از صفحه‌ی ورود مشتریان وارد شوید."
            elif not owner and is_owner:
                error = "این حساب متعلق به صاحب رستوران است. از «ورود صاحب رستوران» وارد شوید."
            else:
                auth_login(request, user)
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
    logout(request)
    return redirect("restaurants:restaurant_list")
