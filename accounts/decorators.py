import logging
from functools import wraps
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponseForbidden

logger = logging.getLogger("accounts.decorators")


def owner_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            logger.info(
                "Anonymous user redirected to owner login from %s",
                request.get_full_path(),
            )
            # کاربر لاگین‌نشده به صفحه‌ی ورود «صاحب رستوران» هدایت می‌شود
            return redirect_to_login(
                request.get_full_path(),
                login_url='accounts:owner_login',
            )
        if request.user.role != 'owner':
            logger.warning(
                "User %s (role=%s) denied access to owner page %s",
                request.user, request.user.role, request.path,
            )
            return HttpResponseForbidden('شما اجازه دسترسی به این بخش را ندارید.')
        return view_func(request, *args, **kwargs)
    return wrapper