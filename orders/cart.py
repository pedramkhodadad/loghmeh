"""
سبد خرید مشتری (ذخیره در Session).

ساختار session["cart"]:  {"<food_id>": <تعداد>}
کلیدها رشته‌اند (چون session به JSON ذخیره می‌شود).
"""
import logging

from restaurants.models import Food

logger = logging.getLogger(__name__)

SESSION_KEY = "cart"


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.user = request.user
        self._data = dict(self.session.get(SESSION_KEY, {}))

    # ------------------------------------------------------------ داخلی
    def _save(self):
        self.session[SESSION_KEY] = self._data
        self.session.modified = True

    def __len__(self):
        return len(self._data)

    # ------------------------------------------------------------ خواندن
    def restaurant_id(self):
        """
        شناسهٔ رستورانی که غذاهای سبد مال آن است؛ برای سبد خالی None.
        اگر اولین غذای سبد دیگر در دیتابیس نباشد، سبد کهنه است و خالی می‌شود.
        """
        if not self._data:
            return None

        first_id = next(iter(self._data))
        restaurant_id = (
            Food.objects.filter(pk=first_id)
            .values_list("restaurant_id", flat=True)
            .first()
        ) if str(first_id).isdigit() else None

        if restaurant_id is None:
            logger.warning("User %s: stale cart cleared (food #%s missing)", self.user, first_id)
            self.clear()
        return restaurant_id

    def load(self):
        """
        آیتم‌های سبد را از دیتابیس می‌خواند.
        خروجی: (items, total, removed_count)
        غذاهایی که دیگر وجود ندارند به‌جای خطای ۴۰۴ از سبد حذف می‌شوند.
        """
        foods = Food.objects.select_related("restaurant").in_bulk(
            [int(i) for i in self._data if str(i).isdigit()]
        )

        items, total, stale = [], 0, []

        for food_id, quantity in self._data.items():
            food = foods.get(int(food_id)) if str(food_id).isdigit() else None

            if food is None:
                stale.append(food_id)
                continue

            item_total = food.price * quantity
            total += item_total
            items.append({
                "food": food,
                "quantity": quantity,
                "item_total": item_total,
            })

        if stale:
            for key in stale:
                self._data.pop(key, None)
            self._save()
            logger.warning("User %s: removed missing foods from cart: %s", self.user, stale)

        return items, total, len(stale)

    # ------------------------------------------------------------ تغییر
    def add(self, food):
        key = str(food.id)
        self._data[key] = self._data.get(key, 0) + 1
        self._save()
        logger.info(
            "User %s added food #%s to cart (quantity now %s)",
            self.user, food.id, self._data[key],
        )

    def remove(self, food_id):
        key = str(food_id)
        if key in self._data:
            del self._data[key]
            self._save()
            logger.info("User %s removed food #%s from cart", self.user, key)

    def update(self, food_id, action):
        """action: "increase" یا "decrease"؛ تعداد صفر یعنی حذف از سبد."""
        key = str(food_id)
        if key not in self._data:
            return

        if action == "increase":
            self._data[key] += 1
        elif action == "decrease":
            self._data[key] -= 1
            if self._data[key] <= 0:
                del self._data[key]
        else:
            logger.warning("User %s sent unknown cart action %r", self.user, action)
            return

        self._save()
        logger.info(
            "User %s %s food #%s in cart (quantity now %s)",
            self.user, action, key, self._data.get(key, 0),
        )

    def clear(self):
        self._data = {}
        self._save()
