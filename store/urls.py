from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("product/<int:product_id>/", views.product_detail, name="product_detail"),

    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile, name="profile"),
    path("profile/delete/", views.delete_profile, name="delete_profile"),
    path("users/<int:user_id>/", views.view_user, name="view_user"),

    path("seller/dashboard/", views.seller_dashboard, name="seller_dashboard"),
    path("seller/products/add/", views.add_product, name="add_product"),
    path("seller/products/<int:product_id>/edit/", views.edit_product, name="edit_product"),
    path("seller/products/<int:product_id>/delete/", views.delete_product, name="delete_product"),
    path("seller/orders/<int:item_id>/confirm/", views.seller_confirm_order, name="seller_confirm_order"),
    path("seller/orders/<int:item_id>/dispatch/", views.seller_dispatch_order, name="seller_dispatch_order"),

    path("admin-panel/dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-panel/products/<int:product_id>/approve/", views.approve_product, name="approve_product"),
    path("admin-panel/products/<int:product_id>/reject/", views.reject_product, name="reject_product"),
    path("admin-panel/users/", views.admin_users, name="admin_users"),
    path("admin-panel/orders/", views.admin_orders, name="admin_orders"),
    path("admin-panel/orders/<int:order_id>/confirm-payment/", views.admin_confirm_payment, name="admin_confirm_payment"),
    path("admin-panel/orders/<int:order_id>/dispatch/", views.admin_dispatch_order, name="admin_dispatch_order"),
    path("admin-panel/orders/<int:order_id>/deliver/", views.admin_mark_delivered, name="admin_mark_delivered"),

    path("cart/", views.view_cart, name="view_cart"),
    path("cart/add/<int:product_id>/", views.add_to_cart, name="add_to_cart"),
    path("cart/remove/<int:cart_item_id>/", views.remove_from_cart, name="remove_from_cart"),

    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.my_orders, name="my_orders"),
    path("orders/<int:order_id>/", views.order_detail, name="order_detail"),
    path("orders/<int:order_id>/payment/", views.order_payment, name="order_payment"),
    path("orders/<int:order_id>/payment/success/", views.stripe_success, name="stripe_success"),
    path("orders/<int:order_id>/request-delivery/", views.request_delivery, name="request_delivery"),
    path("stripe/webhook/", views.stripe_webhook, name="stripe_webhook"),
]
