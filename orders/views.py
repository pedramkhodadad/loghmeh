import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from discounts.models import Discount
from restaurants.active import get_active_restaurant
from restaurants.models import Food
from .cart import Cart
from .forms import CheckoutForm
from .models import Order

logger = logging.getLogger(__name__)


# =====================================================
# مشتری: سبد خرید، ثبت سفارش و پیگیری سفارش‌ها
# =====================================================

def _is_owner(user):
    return user.is_authenticated and user.role == "owner"


def _load_cart(request):
    """(آیتم‌های سبد، مجموع) را برمی‌گرداند و برای غذاهای حذف‌شده پیام می‌دهد."""
    items, total, removed = Cart(request).load()

    if removed:
        messages.warning(request, "بعضی غذاهای سبد دیگر وجود نداشتند و از سبد حذف شدند.")

    return items, total


def cart_detail(request):
    cart_items, total_price = _load_cart(request)

    return render(request, "orders/cart.html", {
        "cart_items": cart_items,
        "total_price": total_price,
    })


@require_POST
def cart_add(request, food_id):
    food = get_object_or_404(
        Food.objects.select_related("restaurant"),
        id=food_id,
        is_available=True,
        restaurant__is_active=True,
    )

    if _is_owner(request.user):
        logger.warning("Owner %s tried to add food #%s to cart", request.user, food.pk)
        messages.error(request, "حساب صاحب رستوران نمی‌تواند سفارش ثبت کند.")
        return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)

    cart = Cart(request)
    cart_restaurant_id = cart.restaurant_id()

    if cart_restaurant_id is not None and cart_restaurant_id != food.restaurant_id:
        logger.info(
            "User %s: food #%s rejected, cart belongs to restaurant #%s",
            request.user, food.pk, cart_restaurant_id,
        )
        messages.warning(
            request,
            "سبد خرید شما شامل غذاهای رستوران دیگری است. ابتدا سبد خرید فعلی را خالی کنید."
        )
        return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)

    cart.add(food)
    messages.success(request, f"{food.name} به سبد خرید اضافه شد.")

    return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)


@require_POST
def cart_remove(request, food_id):
    Cart(request).remove(food_id)
    return redirect("orders:cart")


@require_POST
def cart_update(request, food_id):
    Cart(request).update(food_id, request.POST.get("action"))
    return redirect("orders:cart")


def _checkout_restaurant(cart_items):
    restaurant = None
    for item in cart_items:
        food = item["food"]
        if not food.is_available:
            return None, f"{food.name} دیگر موجود نیست."
        if restaurant is None:
            restaurant = food.restaurant
        elif restaurant.id != food.restaurant_id:
            return None, "سبد خرید نمی‌تواند شامل غذاهای چند رستوران باشد."
    if restaurant and not restaurant.is_active:
        return None, "این رستوران فعلاً سفارش نمی‌پذیرد."
    return restaurant, None


@login_required
@require_POST
def check_discount(request):
    """بررسی کد تخفیف با AJAX، بدون ثبت سفارش و بدون مصرف کد."""
    if _is_owner(request.user):
        return JsonResponse({
            "valid": False,
            "message": "حساب صاحب رستوران نمی‌تواند سفارش ثبت کند.",
        }, status=403)

    cart_items, total_price = _load_cart(request)

    if not cart_items:
        return JsonResponse({
            "valid": False,
            "message": "سبد خرید شما خالی است.",
        }, status=400)

    restaurant, cart_error = _checkout_restaurant(cart_items)

    if cart_error:
        return JsonResponse({"valid": False, "message": cart_error}, status=400)

    code = request.POST.get("discount_code", "").strip()

    if not code:
        return JsonResponse({
            "valid": False,
            "message": "لطفاً کد تخفیف را وارد کنید.",
        }, status=400)

    discount, amount, error = Discount.objects.validate_code(restaurant, code, total_price)

    if error:
        return JsonResponse({"valid": False, "message": error}, status=400)

    logger.info("User %s previewed discount '%s'", request.user, discount.code)

    return JsonResponse({
        "valid": True,
        "message": f"کد تخفیف با موفقیت اعمال شد ({discount.percentage}٪ تخفیف).",
        "discount_amount": str(amount),
        "final_price": str(total_price - amount),
    })


@login_required
def checkout(request):
    if _is_owner(request.user):
        logger.warning("Owner %s tried to open checkout", request.user)
        messages.error(request, "حساب صاحب رستوران نمی‌تواند سفارش ثبت کند.")
        return redirect("restaurants:restaurant_list")

    cart_items, total_price = _load_cart(request)

    if not cart_items:
        messages.warning(request, "سبد خرید شما خالی است.")
        return redirect("orders:cart")

    restaurant, cart_error = _checkout_restaurant(cart_items)

    if cart_error:
        logger.info("Checkout blocked for user %s: %s", request.user, cart_error)
        messages.error(request, cart_error)
        return redirect("orders:cart")

    address = ""
    discount_code = ""
    discount_amount = 0
    final_price = total_price

    def render_checkout(status=200):
        return render(request, "orders/checkout.html", {
            "cart_items": cart_items,
            "total_price": total_price,
            "discount_amount": discount_amount,
            "final_price": final_price,
            "delivery_address": address,
            "discount_code": discount_code,
        }, status=status)

    if request.method == "POST":
        form = CheckoutForm(request.POST)

        # مقدارهای وارد‌شده برای نمایش دوباره‌ی فرم (حتی اگر خطا داشته باشد)
        address = request.POST.get("delivery_address", "").strip()
        discount_code = request.POST.get("discount_code", "").strip()

        if not form.is_valid():
            logger.info(
                "Checkout form invalid for user %s: %s",
                request.user, ",".join(form.errors),
            )
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
            return render_checkout(400)

        address = form.cleaned_data["delivery_address"]
        discount_code = form.cleaned_data["discount_code"]

        with transaction.atomic():
            discount = None

            if discount_code:
                discount, discount_amount, error = Discount.objects.validate_code(
                    restaurant, discount_code, total_price, lock=True
                )

                if error:
                    messages.error(request, error)
                    return render_checkout(400)

                final_price = total_price - discount_amount
                Discount.objects.consume(discount)

            order = Order.objects.create_order(
                customer=request.user,
                restaurant=restaurant,
                cart_items=cart_items,
                delivery_address=address,
                discount=discount,
                discount_amount=discount_amount,
            )

        Cart(request).clear()
        messages.success(request, "سفارش شما با موفقیت ثبت شد.")

        return redirect("orders:my_order_detail", order_id=order.id)

    return render_checkout()


@login_required
def my_orders(request):
    orders = Order.objects.for_customer(request.user)

    return render(request, "orders/my_orders.html", {
        "orders": orders
    })


# مراحل عادی سفارش (برای نوار پیشرفت در جزئیات سفارش مشتری)
ORDER_PROGRESS = [
    Order.Status.PENDING,
    Order.Status.PREPARING,
    Order.Status.SENT,
    Order.Status.DELIVERED,
]


@login_required
def my_order_detail(request, order_id):
    # فقط سفارش‌های خود مشتری؛ سفارش دیگران ۴۰۴ می‌دهد
    order = get_object_or_404(Order.objects.for_customer(request.user), pk=order_id)

    steps = None
    if order.status != Order.Status.CANCELLED:
        current = ORDER_PROGRESS.index(order.status)
        steps = [
            {"label": Order.Status(status).label, "done": index <= current}
            for index, status in enumerate(ORDER_PROGRESS)
        ]

    logger.debug("User %s viewed order #%s", request.user, order.pk)

    return render(request, "orders/my_order_detail.html", {
        "order": order,
        "order_items": order.items.all(),
        "steps": steps,
    })


# =====================================================
# صاحب رستوران: مدیریت سفارش‌های دریافتی
# =====================================================


def _change_status(request, order_id, to_status, ok_msg, err_msg):
    order = get_object_or_404(Order, id=order_id, restaurant__owner=request.user)
    if Order.objects.change_status(order, to_status, changed_by=request.user):
        messages.success(request, ok_msg)
    else:
        messages.error(request, err_msg)
    return redirect('orders:restaurant_order_detail', order_id=order.id)

ORDER_STATUS_COOKIE = "orders_status_filter"
ORDER_STATUS_COOKIE_AGE = 60 * 60 * 24 * 30  # ۳۰ روز


@owner_required
def restaurant_order_list(request):
    restaurant = get_active_restaurant(request)
    valid_statuses = {value for value, _ in Order.Status.choices}

    # اولویت با ?status= است؛ اگر نبود، آخرین انتخاب از Cookie خوانده می‌شود.
    # ?status= خالی یعنی «همه».
    from_query = "status" in request.GET
    if from_query:
        status = request.GET["status"]
    else:
        status = request.COOKIES.get(ORDER_STATUS_COOKIE, "")
    if status not in valid_statuses:
        status = ""

    if restaurant is None:
        orders = Order.objects.none()
    else:
        orders = Order.objects.for_restaurant(restaurant)
        if status:
            orders = orders.filter(status=status)

    response = render(request, 'orders/order_list.html', {
        'orders': orders,
        'status_filter': status,
        'status_choices': Order.Status.choices,
    })

    if from_query:
        if status:
            response.set_cookie(
                ORDER_STATUS_COOKIE, status,
                max_age=ORDER_STATUS_COOKIE_AGE,
                httponly=True,
                samesite="Lax",
                secure=settings.SESSION_COOKIE_SECURE,
            )
        else:
            response.delete_cookie(ORDER_STATUS_COOKIE)
    return response

@owner_required
def restaurant_order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, restaurant__owner=request.user)
    return render(request, 'orders/order_detail.html', {
        'order': order,
        'order_items': order.items.select_related('food'),
    })


@owner_required
@require_POST
def restaurant_order_approve(request, order_id):
    return _change_status(request, order_id, Order.Status.PREPARING,
                          'سفارش تأیید شد.', 'این سفارش در وضعیت قابل تأیید نیست.')


@owner_required
@require_POST
def restaurant_order_cancel(request, order_id):
    return _change_status(request, order_id, Order.Status.CANCELLED,
                          'سفارش لغو شد.', 'این سفارش در وضعیت قابل لغو نیست.')


@owner_required
@require_POST
def restaurant_order_send(request, order_id):
    return _change_status(request, order_id, Order.Status.SENT,
                          'سفارش ارسال شد.', 'این سفارش قابل ارسال نیست.')


@owner_required
@require_POST
def restaurant_order_deliver(request, order_id):
    return _change_status(request, order_id, Order.Status.DELIVERED,
                          'سفارش تحویل داده شد.', 'این سفارش هنوز ارسال نشده است.')