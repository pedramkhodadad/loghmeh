from django.contrib import messages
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


# =====================================================
# مشتری: سبد خرید، ثبت سفارش و پیگیری سفارش‌ها
# =====================================================

def cart_detail(request):
    cart = request.session.get("cart", {})
    cart_items = []
    total_price = 0

    for food_id, quantity in cart.items():
        food = get_object_or_404(Food, id=food_id)

        item_total = food.price * quantity
        total_price += item_total

        cart_items.append({
            "food": food,
            "quantity": quantity,
            "item_total": item_total,
        })

    return render(request, "orders/cart.html", {
        "cart_items": cart_items,
        "total_price": total_price,
    })


@require_POST
def cart_add(request, food_id):
    food = get_object_or_404(Food, id=food_id, is_available=True)

    cart = request.session.get("cart", {})

    # بررسی اینکه سبد خرید متعلق به رستوران دیگری نباشد
    if cart:
        first_food_id = next(iter(cart))
        first_food = get_object_or_404(Food, id=first_food_id)

        if first_food.restaurant_id != food.restaurant_id:
            messages.warning(
                request,
                "سبد خرید شما شامل غذاهای رستوران دیگری است. ابتدا سبد خرید فعلی را خالی کنید."
            )
            return redirect("restaurants:restaurant_detail", pk=food.restaurant.pk)

    food_id = str(food.id)

    cart[food_id] = cart.get(food_id, 0) + 1

    request.session["cart"] = cart
    request.session.modified = True

    messages.success(request, f"{food.name} به سبد خرید اضافه شد.")

    return redirect("restaurants:restaurant_detail", pk=food.restaurant.pk)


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


@login_required
def checkout(request):
    cart = request.session.get("cart", {})

    if not cart:
        messages.warning(request, "سبد خرید شما خالی است.")
        return redirect("orders:cart")

    cart_items = []
    total_price = 0
    restaurant = None

    for food_id, quantity in cart.items():
        food = get_object_or_404(Food, id=food_id)

        if not food.is_available:
            messages.error(request, f"{food.name} دیگر موجود نیست.")
            return redirect("orders:cart")

        if restaurant is None:
            restaurant = food.restaurant

        elif restaurant.id != food.restaurant_id:
            messages.error(request, "سبد خرید نمی‌تواند شامل غذاهای چند رستوران باشد.")
            return redirect("orders:cart")

        item_total = food.price * quantity
        total_price += item_total

        cart_items.append({
            "food": food,
            "quantity": quantity,
            "item_total": item_total,
        })

    discount_amount = 0
    final_price = total_price

    if request.method == "POST":
        address = request.POST.get("delivery_address", "").strip()
        discount_code = request.POST.get("discount_code", "").strip()

        if not address:
            messages.error(request, "لطفاً آدرس تحویل را وارد کنید.")
            return redirect("orders:checkout")

        with transaction.atomic():
            discount = None

            if discount_code:
                now = timezone.now()

                # قفل ردیف تخفیف تا دو سفارش هم‌زمان از سقف max_uses رد نشوند
                discount = Discount.objects.select_for_update().filter(
                    restaurant=restaurant,
                    code__iexact=discount_code,
                    is_active=True,
                    start_date__lte=now,
                    end_date__gte=now,
                ).first()

                if not discount:
                    messages.error(request, "کد تخفیف نامعتبر یا منقضی شده است.")
                    return redirect("orders:checkout")

                if total_price < discount.min_order_amount:
                    messages.error(
                        request,
                        f"حداقل مبلغ سفارش برای این کد تخفیف {discount.min_order_amount:,.0f} تومان است."
                    )
                    return redirect("orders:checkout")

                if discount.max_uses is not None and discount.used_count >= discount.max_uses:
                    messages.error(request, "ظرفیت استفاده از این کد تخفیف تمام شده است.")
                    return redirect("orders:checkout")

                discount_amount = total_price * discount.percentage / 100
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
                status=Order.Status.PENDING,  # صاحب رستوران باید تأیید کند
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

    return render(request, "orders/checkout.html", {
        "cart_items": cart_items,
        "total_price": total_price,
        "discount_amount": discount_amount,
        "final_price": final_price,
    })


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


# =====================================================
# صاحب رستوران: مدیریت سفارش‌های دریافتی
# =====================================================

def _change_status(request, order_id, from_status, to_status, ok_msg, err_msg):
    order = get_object_or_404(Order, id=order_id, restaurant__owner=request.user)
    if order.status != from_status:
        messages.error(request, err_msg)
    else:
        order.status = to_status
        order.save(update_fields=['status'])
        messages.success(request, ok_msg)
    return redirect('orders:restaurant_order_detail', order_id=order.id)


@owner_required
def restaurant_order_list(request):
    orders = (Order.objects.filter(restaurant__owner=request.user)
              .select_related('restaurant', 'customer')
              .prefetch_related('items__food')
              .order_by('-created_at'))
    return render(request, 'orders/order_list.html', {'orders': orders})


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
    S = Order.Status
    return _change_status(request, order_id, S.PENDING, S.PREPARING,
                          'سفارش تأیید شد.', 'این سفارش در وضعیت قابل تأیید نیست.')


@owner_required
@require_POST
def restaurant_order_cancel(request, order_id):
    S = Order.Status
    return _change_status(request, order_id, S.PENDING, S.CANCELLED,
                          'سفارش لغو شد.', 'این سفارش در وضعیت قابل لغو نیست.')


@owner_required
@require_POST
def restaurant_order_send(request, order_id):
    S = Order.Status
    return _change_status(request, order_id, S.PREPARING, S.SENT,
                          'سفارش ارسال شد.', 'این سفارش قابل ارسال نیست.')


@owner_required
@require_POST
def restaurant_order_deliver(request, order_id):
    S = Order.Status
    return _change_status(request, order_id, S.SENT, S.DELIVERED,
                          'سفارش تحویل داده شد.', 'این سفارش هنوز ارسال نشده است.')
