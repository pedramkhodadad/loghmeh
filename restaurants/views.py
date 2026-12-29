import logging
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from .models import Restaurant, Food
from .forms import RestaurantForm, FoodForm
from accounts.decorators import owner_required
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from .active import set_active_restaurant

logger = logging.getLogger(__name__)

# آخرین عبارتی که مشتری جستجو کرده (Cookie، ۳۰ روز)
LAST_SEARCH_COOKIE = "last_search"
LAST_SEARCH_COOKIE_AGE = 60 * 60 * 24 * 30


def _changed(form):
    """Return only validated fields changed by the submitted form."""
    return {name: form.cleaned_data[name] for name in form.changed_data}



def restaurant_list(request):

    query = request.GET.get('q', '').strip()

    restaurants = Restaurant.objects.search(query)

    # اگر مشتری جستجو نکرده، آخرین جستجوی ذخیره‌شده در Cookie را پیشنهاد بده
    last_search = '' if 'q' in request.GET else request.COOKIES.get(LAST_SEARCH_COOKIE, '')[:100]

    response = render(
        request,
        'restaurants/restaurant_list.html',        # صفحهٔ مشتری (طراحی پدرام)
        {
            'restaurants': restaurants,
            'query': query,
            'last_search': last_search,
        }
    )

    if 'q' in request.GET:
        if query:
            response.set_cookie(
                LAST_SEARCH_COOKIE,
                query[:100],
                max_age=LAST_SEARCH_COOKIE_AGE,
                httponly=True,
                samesite='Lax',
                secure=settings.SESSION_COOKIE_SECURE,
            )
        else:
            response.delete_cookie(LAST_SEARCH_COOKIE)

    return response


def restaurant_detail(request, pk):

    restaurant = get_object_or_404(Restaurant, pk=pk)

    # رستوران غیرفعال فقط برای صاحبش قابل مشاهده است
    if not restaurant.is_active and request.user != restaurant.owner:
        raise Http404

    foods = Food.objects.available_for(restaurant)

    logger.debug("User %s viewed restaurant #%s", request.user, restaurant.pk)

    return render(
        request,
        'restaurants/restaurant_detail.html',
        {
            'restaurant': restaurant,
            'foods': foods
        }
    )


def food_detail(request, restaurant_id, food_id):
    """صفحهٔ جزئیات یک غذا برای مشتری (همراه با امتیاز و نظرها)."""

    food = get_object_or_404(
        Food.objects.select_related('restaurant'),
        pk=food_id,
        restaurant_id=restaurant_id,
    )
    restaurant = food.restaurant

    # رستوران غیرفعال فقط برای صاحبش قابل مشاهده است
    if not restaurant.is_active and request.user != restaurant.owner:
        raise Http404

    reviews = food.reviews.select_related('user').order_by('-created_at')
    stats = reviews.aggregate(average=Avg('rating'), count=Count('id'))

    logger.debug("User %s viewed food #%s", request.user, food.pk)

    return render(
        request,
        'restaurants/food_detail.html',
        {
            'food': food,
            'restaurant': restaurant,
            'reviews': reviews,
            'average_rating': stats['average'],
            'reviews_count': stats['count'],
        }
    )


@owner_required
def restaurant_owner_list(request):

    restaurants = Restaurant.objects.for_owner(request.user)

    return render(
        request,
        'restaurants/restaurant_owner_list.html',   # قبلاً restaurant_list.html بود
        {
            'restaurants': restaurants,
            'query': ''
        }
    )


@owner_required
def restaurant_create(request):

    if request.method == 'POST':

        form = RestaurantForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            Restaurant.objects.create_restaurant(
                request.user,
                **form.cleaned_data
            )

            messages.success(
                request,
                'رستوران با موفقیت ایجاد شد.'
            )

            return redirect(
                'restaurants:restaurant_owner_list'
            )

    else:
        form = RestaurantForm()

    return render(
        request,
        'restaurants/restaurant_form.html',
        {'form': form}
    )


@owner_required
def restaurant_update(request, pk):

    restaurant = get_object_or_404(
        Restaurant,
        pk=pk,
        owner=request.user
    )

    if request.method == 'POST':

        form = RestaurantForm(
            request.POST,
            request.FILES,
            instance=restaurant
        )

        if form.is_valid():

            Restaurant.objects.update_restaurant(
                restaurant,
                **_changed(form)
            )

            messages.success(
                request,
                'اطلاعات رستوران ویرایش شد.'
            )

            return redirect(
                'restaurants:restaurant_owner_list'
            )

    else:
        form = RestaurantForm(instance=restaurant)

    return render(
        request,
        'restaurants/restaurant_form.html',
        {
            'form': form,
            'restaurant': restaurant
        }
    )


@owner_required
def restaurant_delete(request, pk):

    restaurant = get_object_or_404(
        Restaurant,
        pk=pk,
        owner=request.user
    )

    if request.method == 'POST':
        if Restaurant.objects.delete_restaurant(restaurant):
            messages.success(request, 'رستوران حذف شد.')
        else:
            messages.error(request, 'این رستوران سفارش ثبت‌شده دارد و قابل حذف نیست. می‌توانید آن را غیرفعال کنید.')
        return redirect('restaurants:restaurant_owner_list')

    return render(
        request,
        'restaurants/restaurant_confirm_delete.html',
        {'restaurant': restaurant}
    )


# ==========================================
# مدیریت غذاها
# ==========================================

@owner_required
def food_list(request, restaurant_id):

    restaurant = get_object_or_404(
        Restaurant,
        id=restaurant_id,
        owner=request.user
    )

    foods = Food.objects.for_restaurant(restaurant)

    return render(
        request,
        'restaurants/food_list.html',
        {
            'restaurant': restaurant,
            'foods': foods
        }
    )


@owner_required
def food_create(request, restaurant_id):

    restaurant = get_object_or_404(
        Restaurant,
        id=restaurant_id,
        owner=request.user
    )

    if request.method == 'POST':

        form = FoodForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            Food.objects.add_food(
                restaurant,
                **form.cleaned_data
            )

            messages.success(
                request,
                'غذا با موفقیت اضافه شد.'
            )

            return redirect(
                'restaurants:food_list',
                restaurant_id=restaurant.id
            )

    else:
        form = FoodForm()

    return render(
        request,
        'restaurants/food_form.html',
        {
            'form': form,
            'restaurant': restaurant,
            'title': 'افزودن غذای جدید'
        }
    )


@owner_required
def food_update(request, restaurant_id, food_id):

    food = get_object_or_404(
        Food,
        id=food_id,
        restaurant__id=restaurant_id,
        restaurant__owner=request.user
    )

    if request.method == 'POST':

        form = FoodForm(
            request.POST,
            request.FILES,
            instance=food
        )

        if form.is_valid():

            Food.objects.update_food(
                food,
                **_changed(form)
            )

            messages.success(
                request,
                'اطلاعات غذا ویرایش شد.'
            )

            return redirect(
                'restaurants:food_list',
                restaurant_id=restaurant_id
            )

    else:
        form = FoodForm(instance=food)

    return render(
        request,
        'restaurants/food_form.html',
        {
            'form': form,
            'restaurant': food.restaurant,
            'title': 'ویرایش غذا'
        }
    )


@owner_required
def food_delete(request, restaurant_id, food_id):

    food = get_object_or_404(
        Food,
        id=food_id,
        restaurant__id=restaurant_id,
        restaurant__owner=request.user
    )

    if request.method == 'POST':
        if Food.objects.delete_food(food):
            messages.success(request, 'غذا حذف شد.')
        else:
            messages.error(
                request,
                'این غذا در سفارش‌های قبلی استفاده شده و قابل حذف نیست. آن را ناموجود کنید.'
            )
        return redirect(
            'restaurants:food_list',
            restaurant_id=restaurant_id
        )

    return render(
        request,
        'restaurants/food_confirm_delete.html',
        {
            'food': food,
            'restaurant': food.restaurant
        }
    )


@owner_required
@require_POST
def food_toggle_availability(request, restaurant_id, food_id):

    food = get_object_or_404(
        Food,
        id=food_id,
        restaurant__id=restaurant_id,
        restaurant__owner=request.user
    )

    Food.objects.toggle_availability(food)

    return redirect(
        'restaurants:food_list',
        restaurant_id=restaurant_id
    )

@owner_required
@require_POST
def restaurant_select(request):
    """انتخاب رستوران فعال پنل."""
    restaurant_id = request.POST.get('restaurant_id', '')
    if not restaurant_id.isdigit():
        raise Http404

    restaurant = get_object_or_404(
        Restaurant,
        pk=int(restaurant_id),
        owner=request.user
    )
    set_active_restaurant(request, restaurant)

    messages.success(request, f'رستوران فعال: {restaurant.name}')

    next_url = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = reverse('restaurants:restaurant_owner_list')
    return redirect(next_url)