from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CartItem, Order, OrderItem, Product, ProductImage, User


@admin.register(User)
class SecondSpinUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("SecondSpin profile", {"fields": ("role", "phone", "address")}),
    )
    list_display = ("username", "email", "role", "is_superuser")


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "category", "price", "status", "created_at")
    list_filter = ("status", "category")
    inlines = [ProductImageInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "total_amount", "payment_status", "order_status", "created_at")
    inlines = [OrderItemInline]


admin.site.register(CartItem)
