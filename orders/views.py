from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.decorators import owner_required
from discounts.models import Discount
from restaurants.models import Food
from .models import Order, OrderItem
from django.conf import settings
from restaurants.active import get_active_restaurant


def _is_owner(user):
    return user.is_authenticated and user.role == "owner"


def _load_cart(request):
    """
    سبد را از session می‌خواند و (آیتم‌ها، مجموع) را برمی‌گرداند.
    غذاهایی که دیگر در دیتابیس نیستند به‌جای ۴۰۴ از سبد حذف می‌شوند.
    """
    cart = request.session.get("cart", {})
    foods = Food.objects.select_related("restaurant").in_bulk(
        [int(i) for i in cart if str(i).isdigit()]
    )

    items, total, stale = [], 0, []

    for food_id, quantity in cart.items():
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
            cart.pop(key, None)
        request.session["cart"] = cart
        request.session.modified = True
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
        messages.error(request, "حساب صاحب رستوران نمی‌تواند سفارش ثبت کند.")
        return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)

    cart = request.session.get("cart", {})

    if cart:
        first_food = Food.objects.filter(pk=next(iter(cart))).first()

        if first_food is None:
            cart = {}
        elif first_food.restaurant_id != food.restaurant_id:
            messages.warning(
                request,
                "سبد خرید شما شامل غذاهای رستوران دیگری است. ابتدا سبد خرید فعلی را خالی کنید."
            )
            return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)

    key = str(food.id)
    cart[key] = cart.get(key, 0) + 1

    request.session["cart"] = cart
    request.session.modified = True

    messages.success(request, f"{food.name} به سبد خرید اضافه شد.")

    return redirect("restaurants:restaurant_detail", pk=food.restaurant_id)


@require_POST
def cart_remove(request, food_id):
    cart = request.session.get("cart", {})
    food_id = str(food_id)

    if food_id in cart:
        del cart[food_id]
        request.session["cart"] = cart
        request.session.modified = True

    return redirect("orders:cart")


@require_POST
def cart_update(request, food_id):
    cart = request.session.get("cart", {})
    food_id = str(food_id)

    if food_id in cart:
        action = request.POST.get("action")

        if action == "increase":
            cart[food_id] += 1

        elif action == "decrease":
            cart[food_id] -= 1

            if cart[food_id] <= 0:
                del cart[food_id]

        request.session["cart"] = cart
        request.session.modified = True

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


def _validate_discount(restaurant, code, total_price, lock=False):
    discounts = Discount.objects
    if lock:
        discounts = discounts.select_for_update()
    discount = discounts.filter(
        restaurant=restaurant,
        code__iexact=code,
        is_active=True,
        start_date__lte=timezone.now(),
        end_date__gte=timezone.now(),
    ).first()
    if discount is None:
        return None, 0, "کد تخفیف نامعتبر یا منقضی شده است."
    if total_price < discount.min_order_amount:
        return None, 0, (
            f"حداقل مبلغ سفارش برای این کد تخفیف "
            f"{discount.min_order_amount:,.0f} تومان است."
        )
    if discount.max_uses is not None and discount.used_count >= discount.max_uses:
        return None, 0, "ظرفیت استفاده از این کد تخفیف تمام شده است."
    amount = total_price * discount.percentage / 100
    return discount, amount, None


@login_required
@require_POST
def check_discount(request):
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
    discount, amount, error = _validate_discount(restaurant, code, total_price)
    if error:
        return JsonResponse({"valid": False, "message": error}, status=400)
    return JsonResponse({
        "valid": True,
        "message": f"کد تخفیف با موفقیت اعمال شد ({discount.percentage}٪ تخفیف).",
        "discount_amount": str(amount),
        "final_price": str(total_price - amount),
    })


@login_required
def checkout(request):
    if _is_owner(request.user):
        messages.error(request, "حساب صاحب رستوران نمی‌تواند سفارش ثبت کند.")
        return redirect("restaurants:restaurant_list")
    cart_items, total_price = _load_cart(request)
    if not cart_items:
        messages.warning(request, "سبد خرید شما خالی است.")
        return redirect("orders:cart")
    restaurant, cart_error = _checkout_restaurant(cart_items)
    if cart_error:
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
        address = request.POST.get("delivery_address", "").strip()
        discount_code = request.POST.get("discount_code", "").strip()
        if not address:
            messages.error(request, "لطفاً آدرس تحویل را وارد کنید.")
            return render_checkout(400)

        with transaction.atomic():
            discount = None
            if discount_code:
                discount, discount_amount, error = _validate_discount(
                    restaurant, discount_code, total_price, lock=True
                )
                if error:
                    messages.error(request, error)
                    return render_checkout(400)
                final_price = total_price - discount_amount
                Discount.objects.filter(pk=discount.pk).update(
                    used_count=F("used_count") + 1
                )

            order = Order.objects.create(
                customer=request.user,
                restaurant=restaurant,
                discount=discount,
                subtotal=total_price,
                discount_amount=discount_amount,
                total_price=final_price,
                status=Order.Status.PENDING,
                delivery_address=address,
            )
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    food=item["food"],
                    quantity=item["quantity"],
                    price=item["food"].price,
                )

        request.session["cart"] = {}
        messages.success(request, "سفارش شما با موفقیت ثبت شد.")
        return redirect("orders:my_orders")
    return render_checkout()


@login_required
def my_orders(request):
    orders = Order.objects.filter(
        customer=request.user
    ).prefetch_related(
        "items__food"
    ).select_related(
        "restaurant"
    ).order_by("-created_at")

    return render(request, "orders/my_orders.html", {
        "orders": orders
    })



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