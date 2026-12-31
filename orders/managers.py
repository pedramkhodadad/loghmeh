"""
Manager های اپ orders (Order).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
import مدل‌های دیگر (مثل OrderItem) را داخل خود متد انجام دهید.
"""
import logging

from django.db import models, transaction

logger = logging.getLogger(__name__)


class OrderManager(models.Manager):
    """
    Manager مدل Order.

    دلیل تعریف: سفارش از دو طرف استفاده می‌شود (مشتری و رستوران) و ساخت آن
    چند مرحله دارد (آیتم‌ها، تخفیف، جمع کل). Manager این منطق را از view جدا
    می‌کند تا ساخت سفارش در یک تراکنش انجام شود و تغییر وضعیت فقط در
    گذارهای مجاز (در انتظار، آماده‌سازی، ارسال، تحویل / لغو) و با لاگ انجام شود.
    """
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

        with transaction.atomic():
            order.status = new_status
            order.save(update_fields=['status'])
            if new_status == "cancelled" and order.discount_id:
                from discounts.models import Discount 
                Discount.objects.restore_use(order.discount)

        logger.info(
            "User %s changed order #%s status: %s -> %s",
            who, order.pk, old_status, new_status,
        )
        return True

    # ------------------------------------------------------------------
    # بخش پدرام (سمت مشتری): سفارش‌های مشتری و ثبت سفارش از روی سبد
    # ------------------------------------------------------------------
    def for_customer(self, user):
        """سفارش‌های یک مشتری، جدیدترین اول."""
        return self._with_details(self.filter(customer=user))

    def create_order(self, customer, restaurant, cart_items, delivery_address,
                     discount=None, discount_amount=0):
        """
        از روی آیتم‌های سبد یک Order و OrderItem ها می‌سازد (در یک تراکنش).
        cart_items: لیست دیکشنری‌هایی با کلیدهای food، quantity و item_total.
        قیمت هر غذا در لحظهٔ سفارش روی OrderItem ذخیره می‌شود.
        """
        from .models import OrderItem  # داخل متد، برای جلوگیری از circular import

        subtotal = sum(item["item_total"] for item in cart_items)

        with transaction.atomic():
            order = self.create(
                customer=customer,
                restaurant=restaurant,
                discount=discount,
                subtotal=subtotal,
                discount_amount=discount_amount,
                total_price=subtotal - discount_amount,
                status=self.model.Status.PENDING,
                delivery_address=delivery_address,
            )
            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    food=item["food"],
                    quantity=item["quantity"],
                    price=item["food"].price,
                )
                for item in cart_items
            ])

        logger.info(
            "User %s created order #%s for restaurant #%s: %s items, total %s%s",
            customer, order.pk, restaurant.pk, len(cart_items), order.total_price,
            f", discount #{discount.pk}" if discount else "",
        )
        return order
