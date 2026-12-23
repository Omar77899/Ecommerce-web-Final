from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.products.models import ProductVariant, StockHistory


def get_reserved_quantity(variant, exclude_order_id=None):
    """Quantity held by unexpired orders, not yet paid/confirmed."""
    from apps.orders.models import Order

    now = timezone.now()
    orders = Order.objects.filter(
        reservation_status=Order.ReservationStatus.RESERVED,
        reservation_expires_at__gt=now,
        items__variant=variant,
    )
    if exclude_order_id:
        orders = orders.exclude(pk=exclude_order_id)
    result = orders.aggregate(total=Sum("items__quantity"))
    return result["total"] or 0


def get_available_stock(variant):
    return max(variant.stock - get_reserved_quantity(variant), 0)


@transaction.atomic
def adjust_stock(*, variant_id, quantity, movement_type, note=""):
    """Admin stock adjustment. Positive quantity adds; negative removes."""
    variant = ProductVariant.objects.select_for_update().get(pk=variant_id)
    if quantity == 0:
        raise ValueError("Stock adjustment quantity cannot be zero.")

    previous = variant.stock
    new_stock = previous + quantity
    if new_stock < 0:
        raise ValueError("Stock cannot become negative.")

    reserved = get_reserved_quantity(variant)
    if new_stock < reserved:
        raise ValueError("New stock cannot be lower than currently reserved quantity.")

    variant.stock = new_stock
    variant.save(update_fields=["stock", "updated_at"])

    StockHistory.objects.create(
        variant=variant,
        movement_type=movement_type,
        quantity=abs(quantity),
        previous_stock=previous,
        new_stock=new_stock,
        note=note,
    )
    return variant
