"""
ساخت داده‌های تستی برای سایت «لقمه».

اجرا:
    python manage.py seed_data            # ساخت (یا به‌روزرسانی) داده‌ها
    python manage.py seed_data --reset    # پاک کردن داده‌های تستی قبلی و ساخت دوباره
    python manage.py seed_data --no-images  # بدون ساخت تصویر

فقط وقتی DEBUG=True است اجرا می‌شود (مگر با --force).
همه‌ی حساب‌های تستی رمز یکسان دارند: Test@12345
"""
import random
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from discounts.models import Discount
from orders.models import Order, OrderItem
from restaurants.models import Food, Restaurant
from reviews.models import Review

PASSWORD = "Test@12345"

# ------------------------------------------------------------------ کاربران
ADMIN = ("admin", "admin@example.com", "مدیر", "سایت")

OWNERS = [
    ("owner1", "owner1@example.com", "علی", "رضایی"),
    ("owner2", "owner2@example.com", "مریم", "احمدی"),
    ("owner3", "owner3@example.com", "حسین", "کریمی"),
]

CUSTOMERS = [
    ("customer1", "customer1@example.com", "سارا", "محمدی"),
    ("customer2", "customer2@example.com", "رضا", "حسینی"),
    ("customer3", "customer3@example.com", "نگار", "کاظمی"),
    ("customer4", "customer4@example.com", "امیر", "صادقی"),  # بدون سفارش
]

# ------------------------------------------------------------------ رستوران‌ها و منو
# هر غذا: (کلید، نام، توضیحات، قیمت به تومان، موجود؟)
RESTAURANTS = {
    "venice": {
        "owner": "owner1",
        "name": "پیتزا ایتالیایی ونیز",
        "description": "پیتزاهای تنوری با خمیر تازه، پنیر موزارلای اصل و سس مخصوص ونیز.",
        "address": "تهران، خیابان ولیعصر، نرسیده به پارک ساعی، پلاک ۱۲",
        "phone": "02112345678",
        "active": True,
        "color": (200, 70, 50),
        "foods": [
            ("special", "پیتزا مخصوص ونیز", "گوشت، قارچ، ژامبون، فلفل دلمه‌ای و پنیر دوبل", 285000, True),
            ("margherita", "پیتزا مارگاریتا", "سس گوجه، پنیر موزارلا و ریحان تازه", 210000, True),
            ("pepperoni", "پیتزا پپرونی", "پپرونی تند و پنیر فراوان", 245000, True),
            ("lasagna", "لازانیا گوشت", "لایه‌های پاستا با گوشت چرخ‌کرده و سس بشامل", 220000, True),
            ("caesar", "سالاد سزار", "کاهو، سینه مرغ گریل، نان تست و سس سزار", 130000, True),
            ("cola", "نوشابه خانواده", "", 35000, True),
            ("fourseason", "پیتزا چهار فصل", "ناموجود برای تست وضعیت «ناموجود»", 260000, False),
        ],
    },
    "niloufar": {
        "owner": "owner1",
        "name": "ساندویچی نیلوفر",
        "description": "ساندویچ‌های داغ و تازه، همبرگر دستی و فلافل به سبک قدیم.",
        "address": "تهران، خیابان انقلاب، کوچه شهید رحیمی، پلاک ۴",
        "phone": "09121234567",
        "active": True,
        "color": (240, 170, 40),
        "foods": [
            ("falafel", "ساندویچ فلافل", "فلافل تازه با ترشی و سس مخصوص", 85000, True),
            ("burger", "همبرگر ویژه", "۱۸۰ گرم گوشت گوساله با پنیر چدار", 175000, True),
            ("hotdog", "هات‌داگ", "سوسیس آلمانی، پنیر و سس", 95000, True),
            ("fries", "سیب‌زمینی سرخ‌کرده", "پرس بزرگ", 60000, True),
            ("koobideh", "ساندویچ کوبیده", "کوبیده گوسفندی روی آتش", 140000, True),
            ("doogh", "دوغ محلی", "", 25000, True),
            ("mexican", "ساندویچ مرغ مکزیکی", "ناموجود برای تست", 150000, False),
        ],
    },
    "shiraz": {
        "owner": "owner2",
        "name": "کباب‌سرای سنتی شیراز",
        "description": "کباب‌های سنتی روی زغال، برنج ایرانی دم‌کشیده و خورش‌های خانگی.",
        "address": "تهران، بلوار کشاورز، خیابان کارگر شمالی، پلاک ۴۵",
        "phone": "02188776655",
        "active": True,
        "color": (140, 90, 50),
        "foods": [
            ("chelo_koobideh", "چلوکباب کوبیده", "دو سیخ کوبیده با برنج و کره", 230000, True),
            ("joojeh", "جوجه‌کباب با استخوان", "مرغ زعفرانی با برنج", 250000, True),
            ("barg", "کباب برگ", "فیله گوسفندی مرینت‌شده", 380000, True),
            ("zereshk", "زرشک‌پلو با مرغ", "مرغ ران با زرشک و زعفران", 210000, True),
            ("mirza", "میرزاقاسمی", "بادمجان کبابی، سیر و گوجه", 120000, True),
            ("mast", "ماست و خیار", "", 40000, True),
            ("soltani", "چلوکباب سلطانی", "ناموجود برای تست", 450000, False),
        ],
    },
    "sahel": {  # رستوران غیرفعال: در لیست عمومی دیده نمی‌شود
        "owner": "owner2",
        "name": "رستوران دریایی ساحل (غیرفعال)",
        "description": "این رستوران غیرفعال است و فقط صاحبش آن را می‌بیند.",
        "address": "بندرعباس، بلوار ساحلی، پلاک ۷",
        "phone": "07633221100",
        "active": False,
        "color": (40, 120, 180),
        "foods": [
            ("trout", "ماهی قزل‌آلا", "گریل‌شده با سبزیجات", 320000, True),
            ("shrimp", "میگو سوخاری", "", 390000, True),
        ],
    },
    "bahar": {  # بدون منو و بدون سفارش: برای تست حالت خالی و حذف رستوران
        "owner": "owner3",
        "name": "شیرینی‌سرای بهار",
        "description": "رستوران بدون منو و بدون سفارش (برای تست حالت خالی و حذف).",
        "address": "اصفهان، خیابان چهارباغ، پلاک ۲۰",
        "phone": "03133445566",
        "active": True,
        "color": (200, 110, 160),
        "foods": [],
    },
}

# ------------------------------------------------------------------ کدهای تخفیف
# (کد، درصد، شروع نسبت به الان (روز)، پایان نسبت به الان (روز)، فعال؟، حداقل سفارش، حداکثر استفاده)
DISCOUNTS = {
    "venice": [
        ("WELCOME10", 10, -30, 60, True, 0, None),       # معمولی و معتبر
        ("BIG20", 20, -10, 30, True, 500000, 50),         # حداقل مبلغ سفارش
        ("MAXED5", 5, -30, 60, True, 0, 2),               # ظرفیت تمام‌شده
        ("EXPIRED15", 15, -60, -5, True, 0, None),        # منقضی‌شده
        ("FUTURE25", 25, 7, 30, True, 0, None),           # هنوز شروع نشده
        ("OFF30", 30, -10, 30, False, 0, None),           # غیرفعال‌شده
    ],
    "niloufar": [
        ("SAND10", 10, -5, 45, True, 100000, None),
    ],
    "shiraz": [
        ("KEBAB15", 15, -5, 45, True, 300000, 100),
    ],
}

ADDRESSES = [
    "تهران، سعادت‌آباد، خیابان سرو غربی، پلاک ۱۸، واحد ۳",
    "تهران، پونک، بلوار همت، کوچه ۵، پلاک ۹",
    "تهران، میدان ونک، خیابان ملاصدرا، برج آسمان، طبقه ۷",
    "تهران، جردن، خیابان گلشن، پلاک ۲۲",
]

# ------------------------------------------------------------------ سفارش‌ها
# (مشتری، رستوران، [(کلید غذا، تعداد)], وضعیت, کد تخفیف, چند روز پیش)
ORDERS = [
    # --- ونیز
    ("customer1", "venice", [("special", 2), ("cola", 1)], "pending", None, 0),
    ("customer2", "venice", [("pepperoni", 1), ("caesar", 1)], "pending", "WELCOME10", 0),
    ("customer1", "venice", [("lasagna", 2), ("margherita", 2)], "preparing", "BIG20", 1),
    ("customer3", "venice", [("special", 1)], "sent", None, 2),
    ("customer2", "venice", [("margherita", 1), ("lasagna", 1)], "delivered", "WELCOME10", 5),
    ("customer1", "venice", [("caesar", 2)], "cancelled", None, 6),
    ("customer3", "venice", [("pepperoni", 1)], "delivered", "MAXED5", 9),
    ("customer1", "venice", [("special", 1)], "delivered", "MAXED5", 12),
    # --- نیلوفر
    ("customer1", "niloufar", [("burger", 2), ("fries", 2)], "pending", "SAND10", 0),
    ("customer3", "niloufar", [("falafel", 3)], "preparing", None, 1),
    ("customer2", "niloufar", [("hotdog", 2), ("doogh", 2)], "delivered", None, 4),
    # --- شیراز
    ("customer2", "shiraz", [("chelo_koobideh", 2), ("mast", 2)], "pending", None, 0),
    ("customer3", "shiraz", [("barg", 1), ("zereshk", 1)], "sent", "KEBAB15", 1),
    ("customer1", "shiraz", [("joojeh", 2)], "delivered", None, 7),
    ("customer3", "shiraz", [("mirza", 2)], "cancelled", None, 10),
    # --- ساحل (رستوران غیرفعال، سفارش قدیمی)
    ("customer1", "sahel", [("trout", 1)], "delivered", None, 20),
]

# ------------------------------------------------------------------ نظرها
# (مشتری، رستوران، کلید غذا، امتیاز، متن)
REVIEWS = [
    ("customer2", "venice", "margherita", 5, "خمیرش عالی بود و خیلی داغ رسید."),
    ("customer2", "venice", "lasagna", 4, "خوشمزه بود ولی کمی شور."),
    ("customer3", "venice", "pepperoni", 3, "معمولی؛ انتظار بیشتری داشتم."),
    ("customer1", "venice", "special", 5, "بهترین پیتزای شهر!"),
    ("customer2", "niloufar", "hotdog", 4, "سریع و تازه."),
    ("customer1", "shiraz", "joojeh", 5, "مرغ کاملاً آبدار و زعفرانی."),
    ("customer1", "sahel", "trout", 2, ""),
]


def _make_image(path: Path, color, seed):
    """یک تصویر ساده‌ی رنگی با دایره‌های تزئینی می‌سازد (نیاز به Pillow)."""
    from PIL import Image, ImageDraw

    rnd = random.Random(seed)
    img = Image.new("RGB", (800, 500), color)
    draw = ImageDraw.Draw(img, "RGBA")
    for _ in range(8):
        r = rnd.randint(40, 160)
        x, y = rnd.randint(0, 800), rnd.randint(0, 500)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(25, 70)))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=85)


class Command(BaseCommand):
    help = "ساخت داده‌های تستی (کاربر، رستوران، غذا، تخفیف، سفارش، نظر)"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="داده‌های تستی قبلی را پاک و دوباره می‌سازد")
        parser.add_argument("--no-images", action="store_true",
                            help="تصویر نمونه نمی‌سازد")
        parser.add_argument("--force", action="store_true",
                            help="اجرا حتی وقتی DEBUG=False است")

    # ---------------------------------------------------------------
    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts["force"]:
            raise CommandError("DEBUG=False است؛ برای اجرا از --force استفاده کنید.")

        self.images = not opts["no_images"]
        if self.images:
            try:
                import PIL  # noqa: F401
            except ImportError:
                self.images = False
                self.stdout.write(self.style.WARNING("Pillow نصب نیست؛ تصویرها ساخته نمی‌شوند."))

        with transaction.atomic():
            if opts["reset"]:
                self._reset()

            users = self._users()
            restaurants, foods = self._restaurants(users)
            discounts = self._discounts(restaurants)
            self._orders(users, restaurants, foods, discounts)
            self._reviews(users, foods)

        self._summary()

    # ---------------------------------------------------------------
    def _reset(self):
        usernames = [ADMIN[0]] + [u[0] for u in OWNERS] + [u[0] for u in CUSTOMERS]
        seed_users = User.objects.filter(username__in=usernames)

        # Order روی customer و restaurant از نوع PROTECT است؛ پس اول سفارش‌ها پاک می‌شوند
        Order.objects.filter(customer__in=seed_users).delete()
        Order.objects.filter(restaurant__owner__in=seed_users).delete()
        Restaurant.objects.filter(owner__in=seed_users).delete()   # غذا و تخفیف cascade
        seed_users.delete()                                        # نظرها cascade
        self.stdout.write("داده‌های تستی قبلی پاک شد.")

    def _users(self):
        users = {}

        def make(username, email, first, last, role, **extra):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={"email": email},
            )
            user.email = email
            user.first_name, user.last_name = first, last
            user.role = role
            user.is_email_verified = True
            for k, v in extra.items():
                setattr(user, k, v)
            user.set_password(PASSWORD)
            user.save()
            users[username] = user

        make(*ADMIN, User.Role.CUSTOMER, is_staff=True, is_superuser=True)
        for row in OWNERS:
            make(*row, User.Role.OWNER)
        for row in CUSTOMERS:
            make(*row, User.Role.CUSTOMER)
        return users

    def _restaurants(self, users):
        restaurants, foods = {}, {}
        media = Path(settings.MEDIA_ROOT)

        for rkey, data in RESTAURANTS.items():
            defaults = {
                "description": data["description"],
                "address": data["address"],
                "phone": data["phone"],
                "is_active": data["active"],
            }
            if self.images:
                rel = f"restaurants/seed_{rkey}.jpg"
                _make_image(media / rel, data["color"], rkey)
                defaults["image"] = rel

            restaurant, _ = Restaurant.objects.update_or_create(
                owner=users[data["owner"]], name=data["name"], defaults=defaults,
            )
            restaurants[rkey] = restaurant

            r, g, b = data["color"]
            for fkey, name, desc, price, available in data["foods"]:
                fdefaults = {
                    "description": desc,
                    "price": Decimal(price),
                    "is_available": available,
                }
                if self.images:
                    rel = f"foods/seed_{rkey}_{fkey}.jpg"
                    rnd = random.Random(f"{rkey}{fkey}")
                    tint = tuple(max(0, min(255, c + rnd.randint(-40, 60))) for c in (r, g, b))
                    _make_image(media / rel, tint, f"{rkey}{fkey}")
                    fdefaults["image"] = rel

                food, _ = Food.objects.update_or_create(
                    restaurant=restaurant, name=name, defaults=fdefaults,
                )
                foods[(rkey, fkey)] = food

        return restaurants, foods

    def _discounts(self, restaurants):
        now = timezone.now()
        discounts = {}
        for rkey, rows in DISCOUNTS.items():
            for code, pct, start, end, active, min_amount, max_uses in rows:
                discount, _ = Discount.objects.update_or_create(
                    restaurant=restaurants[rkey],
                    code=code,
                    defaults={
                        "percentage": pct,
                        "start_date": now + timedelta(days=start),
                        "end_date": now + timedelta(days=end),
                        "is_active": active,
                        "min_order_amount": Decimal(min_amount),
                        "max_uses": max_uses,
                        "used_count": 0,
                    },
                )
                discounts[(rkey, code)] = discount
        return discounts

    def _orders(self, users, restaurants, foods, discounts):
        customer_names = [c[0] for c in CUSTOMERS]
        if Order.objects.filter(customer__username__in=customer_names).exists():
            self.stdout.write(self.style.WARNING(
                "سفارش‌های تستی از قبل وجود دارند و دوباره ساخته نشدند (برای ساخت مجدد از --reset استفاده کنید)."
            ))
            return

        now = timezone.now()
        for i, (cust, rkey, items, status, code, days_ago) in enumerate(ORDERS):
            subtotal = sum(foods[(rkey, fk)].price * qty for fk, qty in items)

            discount = discounts.get((rkey, code)) if code else None
            discount_amount = Decimal(0)
            if discount:
                assert subtotal >= discount.min_order_amount, f"{code}: سفارش کمتر از حداقل مبلغ است"
                discount_amount = (subtotal * discount.percentage / Decimal(100)).quantize(Decimal("0.01"))

            order = Order.objects.create(
                customer=users[cust],
                restaurant=restaurants[rkey],
                discount=discount,
                subtotal=subtotal,
                discount_amount=discount_amount,
                total_price=subtotal - discount_amount,
                status=status,
                delivery_address=ADDRESSES[i % len(ADDRESSES)],
            )
            for fk, qty in items:
                food = foods[(rkey, fk)]
                OrderItem.objects.create(order=order, food=food, quantity=qty, price=food.price)

            # created_at با auto_now_add ست می‌شود؛ برای پخش‌شدن تاریخ‌ها آپدیت می‌کنیم
            Order.objects.filter(pk=order.pk).update(
                created_at=now - timedelta(days=days_ago, hours=(i * 3) % 11)
            )

        # used_count را با سفارش‌های واقعی هم‌خوان می‌کنیم
        for discount in discounts.values():
            Discount.objects.filter(pk=discount.pk).update(
                used_count=Order.objects.filter(discount=discount).count()
            )

    def _reviews(self, users, foods):
        for cust, rkey, fkey, rating, comment in REVIEWS:
            Review.objects.update_or_create(
                user=users[cust], food=foods[(rkey, fkey)],
                defaults={"rating": rating, "comment": comment},
            )

    # ---------------------------------------------------------------
    def _summary(self):
        w = self.stdout.write
        w(self.style.SUCCESS("\nداده‌های تستی آماده است."))
        w(f"\nرمز همه‌ی حساب‌ها: {PASSWORD}\n")
        w("مشتری‌ها  (ورود: /accounts/login/)")
        for u in CUSTOMERS:
            w(f"   {u[0]}")
        w("صاحب رستوران‌ها  (ورود: /accounts/owner/login/)")
        for u in OWNERS:
            w(f"   {u[0]}")
        w(f"ادمین  (ورود: /admin/)\n   {ADMIN[0]}")
        w(f"\nرستوران: {Restaurant.objects.count()} | غذا: {Food.objects.count()} | "
          f"تخفیف: {Discount.objects.count()} | سفارش: {Order.objects.count()} | "
          f"نظر: {Review.objects.count()}")
