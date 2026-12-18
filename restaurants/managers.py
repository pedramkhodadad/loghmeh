"""
Manager های اپ restaurants (Restaurant و Food).

فایل مشترک پدرام و امیرحسین است. برای جلوگیری از conflict در گیت،
هر نفر متدهای خودش را فقط داخل بخش خودش بنویسد.
اگر به مدل دیگری نیاز بود، import را داخل خود متد انجام دهید
(import در بالای فایل باعث circular import می‌شود).
"""
import logging

from django.db import models

logger = logging.getLogger(name)


class RestaurantManager(models.Manager):
    """
    Manager مدل Restaurant.

    دلیل تعریف: کوئری‌های رستوران (فقط فعال‌ها، رستوران‌های یک صاحب، جستجو)
    در چند view تکرار می‌شدند. با Manager این منطق یک‌جا نوشته می‌شود
    و view ها فقط نام متد را صدا می‌زنند.
    """

    # ==================== بخش پدرام: جستجو و نمایش ====================
    # search(query)، active()


    # ==================== بخش امیرحسین: مدیریت ====================
    # for_owner(user)، create_restaurant(owner, **data)، update_restaurant(...)


class FoodManager(models.Manager):
    """
    Manager مدل Food.

    دلیل تعریف: مشتری فقط غذاهای موجود را می‌بیند و صاحب رستوران کل منو را
    مدیریت می‌کند. Manager این دو دید متفاوت را از هم جدا و یک‌جا نگه می‌دارد.
    """

    # ==================== بخش پدرام: جستجو ====================
    # search_by_title(title)، available(restaurant)


    # ==================== بخش امیرحسین: مدیریت منو ====================
    # for_restaurant(restaurant)، add_food(...)، update_food(...)، delete_food(...)