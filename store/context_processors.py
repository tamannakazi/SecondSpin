from django.db.models import Sum


def cart_count(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or user.role != "customer":
        return {"cart_count": 0}
    total = user.cart_items.aggregate(c=Sum("quantity"))["c"] or 0
    return {"cart_count": total}
