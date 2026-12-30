import logging
from django.db import models

logger = logging.getLogger(__name__)


class RestaurantManager(models.Manager):
    """
    Manager مدل Restaurant.

    دلیل تعریف: کوئری‌های رستوران (فقط فعال‌ها، رستوران‌های یک صاحب، جستجو)
    در چند view تکرار می‌شدند. با Manager این منطق یک‌جا نوشته می‌شود
    و view ها فقط نام متد را صدا می‌زنند. ساخت، ویرایش و حذف رستوران هم
    اینجا انجام می‌شود تا لاگ آن‌ها در یک نقطه ثبت شود.
    """
    def for_owner(self, user):
        """رستوران‌های یک صاحب، جدیدترین اول."""
        return self.filter(owner=user).order_by('-created_at')

    def create_restaurant(self, owner, **data):
        restaurant = self.create(owner=owner, **data)
        logger.info(
            "User %s created restaurant #%s '%s'",
            owner, restaurant.pk, restaurant.name,
        )
        return restaurant

    def update_restaurant(self, restaurant, **data):
        for field, value in data.items():
            self.model._meta.get_field(field).save_form_data(restaurant , value)
        restaurant.save()
        logger.info(
            "User %s updated restaurant #%s fields=%s",
            restaurant.owner, restaurant.pk, ",".join(data),
        )
        return restaurant

    def delete_restaurant(self, restaurant):
        """حذف رستوران. اگر سفارش ثبت‌شده داشته باشد حذف نمی‌شود و False برمی‌گردد."""
        pk, name, owner = restaurant.pk, restaurant.name, restaurant.owner
        try:
            restaurant.delete()
        except models.ProtectedError:
            logger.warning(
                "User %s failed to delete restaurant #%s (has orders)", owner, pk
            )
            return False
        logger.info("User %s deleted restaurant #%s '%s'", owner, pk, name)
        return True

    # ------------------------------------------------------------------
    # بخش پدرام (سمت مشتری): نمایش و جستجوی عمومی رستوران‌ها
    # ------------------------------------------------------------------
    def active(self):
        """رستوران‌های فعال (قابل نمایش برای مشتری)."""
        return self.filter(is_active=True)

    def search(self, query):
        """
        جستجو بین رستوران‌های فعال: نام رستوران، توضیحات یا نام غذاهای منو.
        اگر query خالی باشد همهٔ رستوران‌های فعال برمی‌گردد.
        """
        queryset = self.active()
        query = (query or "").strip()
        if query:
            queryset = queryset.filter(
                models.Q(name__icontains=query)
                | models.Q(description__icontains=query)
                | models.Q(foods__name__icontains=query)
            ).distinct()
        if query:
            logger.debug("Restaurant search for %r", query)
        return queryset


class FoodManager(models.Manager):
    """
    Manager مدل Food.

    دلیل تعریف: مشتری فقط غذاهای موجود را می‌بیند و صاحب رستوران کل منو را
    مدیریت می‌کند. Manager این دو دید متفاوت را از هم جدا و یک‌جا نگه می‌دارد
    و عملیات افزودن، ویرایش، حذف و تغییر موجودی را با لاگ انجام می‌دهد.
    """
    def for_restaurant(self, restaurant):
        """کل منوی یک رستوران (موجود و ناموجود)."""
        return self.filter(restaurant=restaurant)

    def add_food(self, restaurant, **data):
        food = self.create(restaurant=restaurant, **data)
        logger.info(
            "User %s added food #%s '%s' to restaurant #%s",
            restaurant.owner, food.pk, food.name, restaurant.pk,
        )
        return food

    def update_food(self, food, **data):
        for field, value in data.items():
            self.model._meta.get_field(field).save_form_data(food , value)
        food.save()
        logger.info(
            "User %s updated food #%s fields=%s",
            food.restaurant.owner, food.pk, ",".join(data),
        )
        return food

    def delete_food(self, food):
        """حذف غذا. اگر در سفارش‌های قبلی باشد حذف نمی‌شود و False برمی‌گردد."""
        pk, name, restaurant = food.pk, food.name, food.restaurant
        try:
            food.delete()
        except models.ProtectedError:
            logger.warning(
                "User %s failed to delete food #%s (used in orders)",
                restaurant.owner, pk,
            )
            return False
        logger.info(
            "User %s deleted food #%s '%s' from restaurant #%s",
            restaurant.owner, pk, name, restaurant.pk,
        )
        return True

    def toggle_availability(self, food):
        food.is_available = not food.is_available
        food.save(update_fields=['is_available'])
        logger.info(
            "User %s set food #%s available=%s",
            food.restaurant.owner, food.pk, food.is_available,
        )
        return food

    # ------------------------------------------------------------------
    # بخش پدرام (سمت مشتری): منوی عمومی
    # ------------------------------------------------------------------
    def available_for(self, restaurant):
        """فقط غذاهای موجود یک رستوران (آنچه مشتری در منو می‌بیند)."""
        return self.filter(restaurant=restaurant, is_available=True)
