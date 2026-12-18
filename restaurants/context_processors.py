from .active import get_active_restaurant
from .models import Restaurant


def owner_panel(request):
    """رستوران فعال و لیست رستوران‌های صاحب را به همه قالب‌ها می‌دهد."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or user.role != "owner":
        return {}
    return {
        "active_restaurant": get_active_restaurant(request),
        "owner_restaurants": Restaurant.objects.for_owner(user),
    }