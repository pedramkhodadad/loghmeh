from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('restaurants/', include('restaurants.urls')),
    # هم سبد خرید/ثبت سفارش مشتری و هم مدیریت سفارش‌های صاحب رستوران (owner/...)
    path('orders/', include('orders.urls')),
    path('discounts/', include('discounts.urls')),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
