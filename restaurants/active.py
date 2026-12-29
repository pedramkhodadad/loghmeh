"""«رستوران فعال» در پنل صاحب رستوران؛ در Session ذخیره می‌شود."""
import logging

from .models import Restaurant

logger = logging.getLogger(__name__)

ACTIVE_RESTAURANT_SESSION_KEY = "active_restaurant_id"


def get_active_restaurant(request):
    """
    رستوران فعالِ صاحب را برمی‌گرداند.
    اگر در Session نباشد یا دیگر مال او نباشد، جدیدترین رستورانش
    انتخاب و ذخیره می‌شود. اگر رستورانی نداشته باشد None برمی‌گردد.
    """
    user = request.user
    if not user.is_authenticated or user.role != "owner":
        return None

    # کش روی request، تا در یک درخواست فقط یک بار کوئری بزند
    if hasattr(request, "_active_restaurant"):
        return request._active_restaurant

    restaurants = Restaurant.objects.for_owner(user)
    restaurant_id = request.session.get(ACTIVE_RESTAURANT_SESSION_KEY)
    restaurant = restaurants.filter(pk=restaurant_id).first() if restaurant_id else None

    if restaurant is None:
        restaurant = restaurants.first()
        if restaurant is not None:
            request.session[ACTIVE_RESTAURANT_SESSION_KEY] = restaurant.pk
        else:
            request.session.pop(ACTIVE_RESTAURANT_SESSION_KEY, None)

    request._active_restaurant = restaurant
    return restaurant


def set_active_restaurant(request, restaurant):
    request.session[ACTIVE_RESTAURANT_SESSION_KEY] = restaurant.pk
    if hasattr(request, "_active_restaurant"):
        del request._active_restaurant
    logger.info(
        "User %s switched active restaurant to #%s", request.user, restaurant.pk
    )