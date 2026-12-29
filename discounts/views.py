
from functools import wraps
from restaurants.active import get_active_restaurant
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from accounts.decorators import owner_required
from .models import Discount
from .forms import DiscountForm

def _changed(form):
    """فقط فیلدهای تغییرکرده‌ی فرم (برای لاگ دقیق‌تر)."""
    return {name: form.cleaned_data[name] for name in form.changed_data}


@owner_required
def discount_list(request):

    restaurant = get_active_restaurant(request)

    if restaurant is None:
        discounts = Discount.objects.none()
    else:
        discounts = Discount.objects.filter(
            restaurant=restaurant
        ).order_by('-start_date')

    return render(
        request,
        'discounts/discount_list.html',
        {
            'discounts': discounts
        }
    )


@owner_required
def discount_create(request):

    if request.method == 'POST':

        form = DiscountForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():

            Discount.objects.create_code(**form.cleaned_data)

            messages.success(
                request,
                'کد تخفیف با موفقیت ایجاد شد.'
            )

            return redirect('discounts:discount_list')

    else:
        restaurant = get_active_restaurant(request)
        form = DiscountForm(user=request.user , initial = {'restaurant': restaurant.pk} if restaurant else {})

    return render(
        request,
        'discounts/discount_form.html',
        {
            'form': form,
            'title': 'ایجاد کد تخفیف'
        }
    )


@owner_required
def discount_update(request, pk):

    discount = get_object_or_404(
        Discount,
        pk=pk,
        restaurant__owner=request.user
    )

    if request.method == 'POST':

        form = DiscountForm(
            request.POST,
            instance=discount,
            user=request.user
        )

        if form.is_valid():

            Discount.objects.update_code(
                discount,
                **_changed(form)
            )

            messages.success(
                request,
                'کد تخفیف با موفقیت ویرایش شد.'
            )

            return redirect('discounts:discount_list')

    else:

        form = DiscountForm(
            instance=discount,
            user=request.user
        )

    return render(
        request,
        'discounts/discount_form.html',
        {
            'form': form,
            'discount': discount,
            'title': 'ویرایش کد تخفیف'
        }
    )


@owner_required
@require_POST
def discount_toggle(request, pk):

    discount = get_object_or_404(
        Discount,
        pk=pk,
        restaurant__owner=request.user
    )

    Discount.objects.toggle_active(discount)

    messages.success(
        request,
        'وضعیت کد تخفیف تغییر کرد.'
    )

    return redirect('discounts:discount_list')
