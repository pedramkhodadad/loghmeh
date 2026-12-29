from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    # ---------- مشتری: سبد خرید و سفارش‌ها ----------
    path('cart/', views.cart_detail, name='cart'),
    path('cart/add/<int:food_id>/', views.cart_add, name='cart_add'),
    path('cart/remove/<int:food_id>/', views.cart_remove, name='cart_remove'),
    path('cart/update/<int:food_id>/', views.cart_update, name='cart_update'),
    path('checkout/', views.checkout, name='checkout'),
    path('checkout/check-discount/', views.check_discount, name='check_discount'),
    path('my-orders/', views.my_orders, name='my_orders'),
    path('my-orders/<int:order_id>/', views.my_order_detail, name='my_order_detail'),

    # ---------- صاحب رستوران: مدیریت سفارش‌ها ----------
    path('owner/', views.restaurant_order_list, name='restaurant_order_list'),
    path('owner/<int:order_id>/', views.restaurant_order_detail, name='restaurant_order_detail'),
    path('owner/<int:order_id>/approve/', views.restaurant_order_approve, name='restaurant_order_approve'),
    path('owner/<int:order_id>/cancel/', views.restaurant_order_cancel, name='restaurant_order_cancel'),
    path('owner/<int:order_id>/send/', views.restaurant_order_send, name='restaurant_order_send'),
    path('owner/<int:order_id>/deliver/', views.restaurant_order_deliver, name='restaurant_order_deliver'),
]
