from functools import wraps
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_login_out, authenticate
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .forms import ProductForm, ProfileForm, RegisterForm
from .models import (
    CATEGORY_CHOICES, CONDITION_CHOICES, CartItem, Order, OrderItem,
    Product, ProductImage, User,
)

try:
    import stripe
    STRIPE_AVAILABLE = True
except ImportError:
    STRIPE_AVAILABLE = False


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(request, *args, **kwargs):
            if request.user.role not in roles and not request.user.is_superuser:
                return render(request, "store/error.html", {"code": 403,
                              "message": "You don't have permission to view this page."}, status=403)
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


# ---------------------------------------------------------------------------
# Public browsing
# ---------------------------------------------------------------------------

def index(request):
    products = Product.objects.filter(status="approved")
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    condition = request.GET.get("condition", "").strip()
    max_price = request.GET.get("max_price", "").strip()

    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if category:
        products = products.filter(category=category)
    if condition:
        products = products.filter(condition=condition)
    if max_price:
        try:
            products = products.filter(price__lte=float(max_price))
        except ValueError:
            pass

    return render(request, "store/index.html", {
        "products": products,
        "categories": CATEGORY_CHOICES,
        "conditions": CONDITION_CHOICES,
        "filters": {"q": q, "category": category, "condition": condition, "max_price": max_price},
    })


def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    user = request.user
    if product.status != "approved":
        allowed = user.is_authenticated and (user.role == "admin" or user.is_superuser or user.id == product.seller_id)
        if not allowed:
            from django.http import Http404
            raise Http404
    return render(request, "store/product_detail.html", {
        "product": product,
        "gallery": product.images.all(),
    })


# ---------------------------------------------------------------------------
# Auth / Profile
# ---------------------------------------------------------------------------

def register(request):
    if request.user.is_authenticated:
        return redirect("index")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = form.cleaned_data["role"]
            user.save()
            messages.success(request, "Account created successfully. Please log in.")
            return redirect("login")
        for field, errors in form.errors.items():
            for err in errors:
                messages.error(request, err)
        return render(request, "store/register.html", {"form": form})
    return render(request, "store/register.html", {"form": RegisterForm()})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("index")
    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user_obj = User.objects.filter(Q(username=identifier) | Q(email__iexact=identifier)).first()
        user = authenticate(request, username=user_obj.username, password=password) if user_obj else None
        if user is None:
            messages.error(request, "Invalid username or password.")
            return render(request, "store/login.html")
        auth_login(request, user)
        messages.success(request, f"Welcome back, {user.username}!")
        next_url = request.GET.get("next")
        if next_url:
            return redirect(next_url)
        if user.role == "admin" or user.is_superuser:
            return redirect("admin_dashboard")
        if user.role == "seller":
            return redirect("seller_dashboard")
        return redirect("index")
    return render(request, "store/login.html")


def logout_view(request):
    auth_login_out(request)
    messages.info(request, "You have been logged out.")
    return redirect("index")


@login_required
def profile(request):
    user = request.user
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user)
        new_password = request.POST.get("new_password", "").strip()
        if form.is_valid():
            user = form.save(commit=False)
            if new_password:
                if len(new_password) < 6:
                    messages.error(request, "Password must be at least 6 characters.")
                    return render(request, "store/profile.html", {"user": request.user})
                user.set_password(new_password)
            user.save()
            if new_password:
                from django.contrib.auth import update_session_auth_hash
                update_session_auth_hash(request, user)
            messages.success(request, "Profile updated.")
            return redirect("profile")
        for field, errors in form.errors.items():
            for err in errors:
                messages.error(request, err)
    return render(request, "store/profile.html", {"user": user})


@require_POST
@login_required
def delete_profile(request):
    user = request.user
    auth_login_out(request)
    user.delete()
    messages.info(request, "Your account has been deleted.")
    return redirect("index")


@login_required
def view_user(request, user_id):
    if request.user.role != "admin" and not request.user.is_superuser and request.user.id != user_id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    target = get_object_or_404(User, id=user_id)
    return render(request, "store/view_user.html", {"profile_user": target})


# ---------------------------------------------------------------------------
# Product Module — Seller
# ---------------------------------------------------------------------------

@role_required("seller")
def seller_dashboard(request):
    products = Product.objects.filter(seller=request.user)
    order_items = (OrderItem.objects
                   .filter(seller=request.user)
                   .select_related("order", "order__customer")
                   .order_by("-order__created_at"))
    return render(request, "store/seller_dashboard.html", {
        "products": products, "orders": order_items,
    })


def _save_gallery_images(request, product, clear_existing=False):
    if clear_existing:
        pass  # existing images are kept; new ones are just appended
    files = request.FILES.getlist("images")
    existing_count = product.images.count()
    for i, f in enumerate(files):
        ProductImage.objects.create(
            product=product, image=f, is_primary=(existing_count == 0 and i == 0)
        )


@role_required("seller")
def add_product(request):
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.status = "pending"
            product.save()
            _save_gallery_images(request, product)
            messages.success(request, "Product submitted for admin approval.")
            return redirect("seller_dashboard")
        for field, errors in form.errors.items():
            for err in errors:
                messages.error(request, err)
    else:
        form = ProductForm()
    return render(request, "store/product_form.html", {"form": form, "product": None})


@role_required("seller")
def edit_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if product.seller_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)

    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            product = form.save(commit=False)
            product.status = "pending"  # re-review after edits
            product.save()
            _save_gallery_images(request, product)
            remove_ids = request.POST.getlist("remove_image")
            if remove_ids:
                ProductImage.objects.filter(id__in=remove_ids, product=product).delete()
            messages.success(request, "Product updated and resubmitted for approval.")
            return redirect("seller_dashboard")
        for field, errors in form.errors.items():
            for err in errors:
                messages.error(request, err)
    else:
        form = ProductForm(instance=product)
    return render(request, "store/product_form.html", {
        "form": form, "product": product, "gallery": product.images.all(),
    })


@require_POST
@role_required("seller")
def delete_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if product.seller_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    product.delete()
    messages.info(request, "Product deleted.")
    return redirect("seller_dashboard")


@require_POST
@role_required("seller")
def seller_confirm_order(request, item_id):
    item = get_object_or_404(OrderItem, id=item_id)
    if item.seller_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    item.item_status = "confirmed"
    item.save()
    item.order.sync_status_from_items()
    messages.success(request, "Order item confirmed.")
    return redirect("seller_dashboard")


@require_POST
@role_required("seller")
def seller_dispatch_order(request, item_id):
    item = get_object_or_404(OrderItem, id=item_id)
    if item.seller_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    item.item_status = "shipped"
    item.save()
    item.order.sync_status_from_items()
    messages.success(request, "Order item marked as shipped.")
    return redirect("seller_dashboard")


# ---------------------------------------------------------------------------
# Product Module — Admin
# ---------------------------------------------------------------------------

@role_required("admin")
def admin_dashboard(request):
    products = Product.objects.select_related("seller").all()
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if q:
        products = products.filter(name__icontains=q)
    if status:
        products = products.filter(status=status)

    return render(request, "store/admin_dashboard.html", {
        "products": products,
        "pending_count": Product.objects.filter(status="pending").count(),
        "user_count": User.objects.count(),
        "order_count": Order.objects.count(),
        "filters": {"q": q, "status": status},
    })


@require_POST
@role_required("admin")
def approve_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    product.status = "approved"
    product.save()
    messages.success(request, "Product approved.")
    return redirect("admin_dashboard")


@require_POST
@role_required("admin")
def reject_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    product.status = "rejected"
    product.save()
    messages.info(request, "Product rejected.")
    return redirect("admin_dashboard")


@role_required("admin")
def admin_users(request):
    return render(request, "store/admin_users.html", {"users": User.objects.all()})


@role_required("admin")
def admin_orders(request):
    orders = Order.objects.select_related("customer").all()
    return render(request, "store/admin_orders.html", {"orders": orders})


@require_POST
@role_required("admin")
def admin_confirm_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    order.payment_status = "paid"
    order.save()
    messages.success(request, "Payment confirmed for order.")
    return redirect("admin_orders")


@require_POST
@role_required("admin")
def admin_dispatch_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    order.items.update(item_status="shipped")
    order.sync_status_from_items()
    messages.success(request, "Order dispatched to delivery.")
    return redirect("admin_orders")


@require_POST
@role_required("admin")
def admin_mark_delivered(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    order.items.update(item_status="delivered")
    order.sync_status_from_items()
    messages.success(request, "Order marked as delivered.")
    return redirect("admin_orders")


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

@role_required("customer")
def view_cart(request):
    items = CartItem.objects.filter(customer=request.user).select_related("product")
    total = sum(i.subtotal for i in items)
    return render(request, "store/cart.html", {"items": items, "total": total})


@require_POST
@role_required("customer")
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id, status="approved")
    _, created = CartItem.objects.get_or_create(customer=request.user, product=product)
    if created:
        messages.success(request, "Added to cart.")
    else:
        messages.info(request, "This item is already in your cart.")
    return redirect(request.META.get("HTTP_REFERER") or "index")


@require_POST
@role_required("customer")
def remove_from_cart(request, cart_item_id):
    item = get_object_or_404(CartItem, id=cart_item_id)
    if item.customer_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    item.delete()
    messages.info(request, "Item removed from cart.")
    return redirect("view_cart")


# ---------------------------------------------------------------------------
# Order Module — Customer checkout
# ---------------------------------------------------------------------------

@role_required("customer")
def checkout(request):
    items = CartItem.objects.filter(customer=request.user).select_related("product")
    if not items:
        messages.warning(request, "Your cart is empty.")
        return redirect("view_cart")
    total = sum(i.subtotal for i in items)

    if request.method == "POST":
        address = request.POST.get("address", "").strip() or request.user.address
        if not address:
            messages.error(request, "Please provide a delivery address.")
            return render(request, "store/checkout.html", {"items": items, "total": total, "user": request.user})

        order = Order.objects.create(customer=request.user, total_amount=total, delivery_address=address)
        for item in items:
            OrderItem.objects.create(
                order=order, product=item.product, seller=item.product.seller,
                product_name=item.product.name, price=item.product.price, quantity=item.quantity,
            )
            item.product.status = "sold"
            item.product.save()
        items.delete()
        messages.success(request, "Order placed! Proceed to payment.")
        return redirect("order_payment", order_id=order.id)

    return render(request, "store/checkout.html", {"items": items, "total": total, "user": request.user})


@role_required("customer")
def my_orders(request):
    orders = Order.objects.filter(customer=request.user)
    return render(request, "store/orders.html", {"orders": orders})


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    items = order.items.all()
    user = request.user
    is_owner = order.customer_id == user.id
    is_seller_of_item = items.filter(seller=user).exists()
    if user.role != "admin" and not user.is_superuser and not is_owner and not is_seller_of_item:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    return render(request, "store/order_detail.html", {"order": order, "items": items})


# ---------------------------------------------------------------------------
# Payment & Delivery Module
# ---------------------------------------------------------------------------

def _stripe_configured():
    return STRIPE_AVAILABLE and bool(settings.STRIPE_SECRET_KEY)


@role_required("customer")
def order_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if order.customer_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    if order.payment_status == "paid":
        messages.info(request, "This order has already been paid for.")
        return redirect("order_detail", order_id=order.id)

    stripe_ready = _stripe_configured()

    if request.method == "POST":
        if stripe_ready:
            stripe.api_key = settings.STRIPE_SECRET_KEY
            line_items = [{
                "price_data": {
                    "currency": "inr",
                    "product_data": {"name": item.product_name},
                    "unit_amount": int(item.price * 100),
                },
                "quantity": item.quantity,
            } for item in order.items.all()]
            session = stripe.checkout.Session.create(
                mode="payment",
                line_items=line_items,
                success_url=f"{settings.SITE_URL}{reverse('stripe_success', args=[order.id])}?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{settings.SITE_URL}{reverse('order_payment', args=[order.id])}",
                metadata={"order_id": str(order.id)},
            )
            order.stripe_checkout_session_id = session.id
            order.save(update_fields=["stripe_checkout_session_id"])
            return redirect(session.url, permanent=False)
        else:
            # Simulated gateway fallback — always succeeds. Used when no
            # Stripe API keys are configured, so the app still runs end to end.
            method = request.POST.get("payment_method", "Card")
            order.payment_status = "paid"
            order.payment_method = method
            order.save()
            messages.success(request, "Payment successful! The seller has been notified.")
            return redirect("order_detail", order_id=order.id)

    return render(request, "store/payment.html", {
        "order": order, "items": order.items.all(), "stripe_ready": stripe_ready,
        "stripe_public_key": settings.STRIPE_PUBLIC_KEY,
    })


@role_required("customer")
def stripe_success(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if order.customer_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    session_id = request.GET.get("session_id")
    if _stripe_configured() and session_id:
        stripe.api_key = settings.STRIPE_SECRET_KEY
        session = stripe.checkout.Session.retrieve(session_id)
        if session.payment_status == "paid":
            order.payment_status = "paid"
            order.payment_method = "Stripe Checkout"
            order.stripe_payment_intent_id = session.payment_intent or ""
            order.save()
            messages.success(request, "Payment successful! The seller has been notified.")
        else:
            messages.warning(request, "We couldn't confirm payment yet. If you completed checkout, this should update shortly.")
    return redirect("order_detail", order_id=order.id)


@csrf_exempt
def stripe_webhook(request):
    """Optional: point a Stripe webhook here for reliable payment confirmation
    (recommended for production instead of relying solely on the success redirect)."""
    if not _stripe_configured():
        return HttpResponse(status=404)
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    try:
        if settings.STRIPE_WEBHOOK_SECRET:
            event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        else:
            event = json.loads(payload)
    except Exception:
        return HttpResponse(status=400)

    event_type = event["type"] if isinstance(event, dict) else event.type
    data_object = event["data"]["object"] if isinstance(event, dict) else event.data.object
    if event_type == "checkout.session.completed":
        order_id = data_object.get("metadata", {}).get("order_id")
        if order_id:
            Order.objects.filter(id=order_id).update(
                payment_status="paid", payment_method="Stripe Checkout",
                stripe_payment_intent_id=data_object.get("payment_intent", ""),
            )
    return HttpResponse(status=200)


@require_POST
@role_required("customer")
def request_delivery(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if order.customer_id != request.user.id:
        return render(request, "store/error.html", {"code": 403, "message": "Forbidden"}, status=403)
    if order.payment_status != "paid":
        messages.warning(request, "Please complete payment before requesting delivery.")
        return redirect("order_payment", order_id=order.id)
    order.items.filter(item_status="placed").update(item_status="confirmed")
    order.sync_status_from_items()
    messages.success(request, "Delivery requested.")
    return redirect("order_detail", order_id=order.id)
