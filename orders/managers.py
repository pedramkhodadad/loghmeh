"""
Manager های اپ orders (Order).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
import مدل‌های دیگر (مثل OrderItem) را داخل خود متد انجام دهید.
"""
import logging

from django.db import models

logger = logging.getLogger(name)


class OrderManager(models.Manager):
    """
    Manager مدل Order.

    دلیل تعریف: سفارش از دو طرف استفاده می‌شود (مشتری و رستوران) و ساخت آن
    چند مرحله دارد (آیتم‌ها، تخفیف، جمع کل). Manager این منطق را از view جدا
    می‌کند تا ساخت سفارش و تغییر وضعیت در یک نقطه و با لاگ مشخص انجام شود.
    """

    # ==================== بخش پدرام: سمت مشتری ====================
    # for_customer(user)، create_from_cart(user, cart, discount_code)،
    # current_status(order_id)


    # ==================== بخش امیرحسین: سمت رستوران ====================
    # for_restaurant(restaurant)، pending()، change_status(order, new_status)