import logging

logger = logging.getLogger("restaurants.access")

IGNORED_PREFIXES = ("/static/", "/media/", "/favicon.ico")


def access_denied_log_middleware(get_response):
    """پاسخ‌های 403 و 404 را با WARNING لاگ می‌کند."""

    def middleware(request):
        response = get_response(request)
        if (
            response.status_code in (403, 404)
            and not request.path.startswith(IGNORED_PREFIXES)
        ):
            user = request.user if request.user.is_authenticated else "anonymous"
            logger.warning(
                "User %s got %s on %s %s",
                user, response.status_code, request.method, request.path,
            )
        return response

    return middleware