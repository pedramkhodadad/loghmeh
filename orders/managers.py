"""
Manager های اپ orders (Order).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
import مدل‌های دیگر (مثل OrderItem) را داخل خود متد انجام دهید.
"""
import logging

from django.db import models

logger = logging.getLogger(__name__)


class OrderManager(models.Manager):
    # گذارهای مجاز وضعیت: وضعیت فعلی -> وضعیت‌های بعدیِ مجاز
    STATUS_TRANSITIONS = {
        "pending": ("preparing", "cancelled"),
        "preparing": ("sent",),
        "sent": ("delivered",),
    }

    def _with_details(self, queryset):
        return (
            queryset
            .select_related('restaurant', 'customer')
            .prefetch_related('items__food')
            .order_by('-created_at')
        )

    def for_restaurant(self, restaurant):
        """سفارش‌های دریافتی یک رستوران."""
        return self._with_details(self.filter(restaurant=restaurant))

    def for_owner(self, user):
        """سفارش‌های همه رستوران‌های یک صاحب."""
        return self._with_details(self.filter(restaurant__owner=user))

    def pending(self, restaurant=None):
        """سفارش‌های در انتظار تأیید (اختیاری: فقط یک رستوران)."""
        queryset = self.filter(status=self.model.Status.PENDING)
        if restaurant is not None:
            queryset = queryset.filter(restaurant=restaurant)
        return self._with_details(queryset)

    def change_status(self, order, new_status, changed_by=None):
        """
        وضعیت سفارش را تغییر می‌دهد.
        اگر گذار مجاز نباشد چیزی تغییر نمی‌کند و False برمی‌گردد.
        """
        old_status = str(order.status)
        new_status = str(new_status)
        who = changed_by or "system"

        if new_status not in self.STATUS_TRANSITIONS.get(old_status, ()):
            logger.warning(
                "User %s tried invalid status change on order #%s: %s -> %s",
                who, order.pk, old_status, new_status,
            )
            return False

        order.status = new_status
        order.save(update_fields=['status'])
        logger.info(
            "User %s changed order #%s status: %s -> %s",
            who, order.pk, old_status, new_status,
        )
        return True