"""
Manager های اپ discounts (Discount).

فایل مشترک پدرام و امیرحسین است؛ هر نفر فقط در بخش خودش بنویسد.
"""
import logging

from django.db import models

logger = logging.getLogger(name)


class DiscountManager(models.Manager):
    """
    Manager مدل Discount.

    دلیل تعریف: قوانین کد تخفیف (فعال بودن، تاریخ، حداقل مبلغ، سقف استفاده)
    باید در همه جا یکسان بررسی شوند. Manager این قوانین را یک‌جا نگه می‌دارد
    تا هم پنل مدیریت و هم ثبت سفارش از یک منطق استفاده کنند.
    """

    # ==================== بخش پدرام: اعمال کد ====================
    # validate(code, order_total)


    # ==================== بخش امیرحسین: مدیریت ====================
    # create_code(...)، active_codes(restaurant)، deactivate(code)، update_code(...)