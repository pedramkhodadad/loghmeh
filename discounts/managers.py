"""
Manager های اپ discounts (Discount).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
"""
import logging

from django.db import models
from django.utils import timezone

logger = logging.getLogger(__name__)


class DiscountManager(models.Manager):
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