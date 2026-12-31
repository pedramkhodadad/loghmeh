"""
Manager های اپ discounts (Discount).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
"""
import logging
from decimal import Decimal , ROUND_HALF_UP
from django.db import models
from django.utils import timezone

logger = logging.getLogger(__name__)


class DiscountManager(models.Manager):
    """
    Manager مدل Discount.

    دلیل تعریف: قوانین کد تخفیف (فعال بودن، بازه‌ی زمانی، حداقل مبلغ، سقف
    استفاده) باید در همه‌جا یکسان بررسی شوند. Manager این قوانین را یک‌جا
    نگه می‌دارد تا هم پنل مدیریت و هم ثبت سفارش مشتری از یک منطق استفاده کنند.
    """
    def create_code(self, restaurant, code, percentage, start_date, end_date,
                    min_order_amount=0, max_uses=None):
        discount = self.create(
            restaurant=restaurant,
            code=code.strip().upper(),
            percentage=percentage,
            start_date=start_date,
            end_date=end_date,
            min_order_amount=min_order_amount,
            max_uses=max_uses,
        )
        logger.info(
            "User %s created discount '%s' (%s%%) for restaurant #%s",
            restaurant.owner, discount.code, percentage, restaurant.pk,
        )
        return discount
    
    def for_restaurant(self, restaurant):
        """همه‌ی کدهای یک رستوران، جدیدترین اول."""
        return self.filter(restaurant=restaurant).order_by('-start_date')

    def active_codes(self, restaurant=None):
        """کدهای فعال که الان در بازه زمانی معتبرند."""
        now = timezone.now()
        queryset = self.filter(
            is_active=True, start_date__lte=now, end_date__gte=now
        )
        if restaurant is not None:
            queryset = queryset.filter(restaurant=restaurant)
        return queryset

    def update_code(self, discount, **data):
        if 'code' in data:
            data['code'] = data['code'].strip().upper()
        for field, value in data.items():
            setattr(discount, field, value)
        discount.save()
        logger.info(
            "User %s updated discount #%s fields=%s",
            discount.restaurant.owner, discount.pk, ",".join(data),
        )
        return discount

    def deactivate(self, discount):
        discount.is_active = False
        discount.save(update_fields=['is_active'])
        logger.info(
            "User %s deactivated discount #%s '%s'",
            discount.restaurant.owner, discount.pk, discount.code,
        )
        return discount

    def toggle_active(self, discount):
        """فعال/غیرفعال کردن (مثل دکمه فعلی لیست کدهای تخفیف)."""
        discount.is_active = not discount.is_active
        discount.save(update_fields=['is_active'])
        logger.info(
            "User %s set discount #%s active=%s",
            discount.restaurant.owner, discount.pk, discount.is_active,
        )
        return discount

    
    def validate_code(self, restaurant, code, total_price, lock=False):
        """
        کد تخفیف را برای یک رستوران و مبلغ سبد بررسی می‌کند.

        خروجی: (discount, discount_amount, error)
        اگر کد معتبر نباشد discount=None و error یک پیام فارسی است.
        lock=True ردیف کد را قفل می‌کند (فقط داخل transaction.atomic)؛
        تا دو سفارش هم‌زمان از سقف max_uses رد نشوند.
        """
        queryset = self.select_for_update() if lock else self.all()
        now = timezone.now()
        discount = queryset.filter(
            restaurant=restaurant,
            code__iexact=code,
            is_active=True,
            start_date__lte=now,
            end_date__gte=now,
        ).first()

        if discount is None:
            logger.info(
                "Discount code %r rejected for restaurant #%s: invalid or expired",
                code, restaurant.pk,
            )
            return None, 0, "کد تخفیف نامعتبر یا منقضی شده است."

        if total_price < discount.min_order_amount:
            logger.info(
                "Discount '%s' rejected: total %s below minimum %s",
                discount.code, total_price, discount.min_order_amount,
            )
            return None, 0, (
                f"حداقل مبلغ سفارش برای این کد تخفیف "
                f"{discount.min_order_amount:,.0f} تومان است."
            )

        if discount.max_uses is not None and discount.used_count >= discount.max_uses:
            logger.info("Discount '%s' rejected: usage limit reached", discount.code)
            return None, 0, "ظرفیت استفاده از این کد تخفیف تمام شده است."

        amount = (total_price * discount.percentage / 100).quantize(Decimal("1"), rounding = ROUND_HALF_UP)
        return discount, amount, None

    def consume(self, discount):
        """یک بار استفاده از کد را ثبت می‌کند (به‌صورت اتمیک با F)."""
        self.filter(pk=discount.pk).update(used_count=models.F("used_count") + 1)
        logger.info("Discount #%s '%s' used once", discount.pk, discount.code)

    def restore_use(self, discount):
        """یک بار استفاده را برمی‌گرداند (مثلاً بعد از لغو سفارش)."""
        self.filter(pk=discount.pk, used_count__gt=0).update(
            used_count=models.F("used_count") - 1
        )
        logger.info("Discount #%s '%s' use restored", discount.pk, discount.code)