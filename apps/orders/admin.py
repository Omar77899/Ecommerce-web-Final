from django.contrib import admin

from apps.orders.models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = [
        "variant",
        "product_name",
        "variant_details",
        "sku",
        "price",
        "quantity",
        "subtotal",
    ]

    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "order_number",
        "user",
        "status",
        "payment_method",
        "payment_status",
        "total_amount",
        "created_at",
    ]

    list_select_related = ["user"]

    list_filter = [
        "status",
        "payment_method",
        "payment_status",
        "created_at",
    ]

    search_fields = [
        "order_number",
        "user__email",
    ]

    readonly_fields = [
        "order_number",
        "user",
        "total_amount",
        "payment_method",
        "shipping_full_name",
        "shipping_phone",
        "shipping_address_line",
        "shipping_city",
        "shipping_postal_code",
        "created_at",
        "updated_at",
    ]

    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "order",
        "product_name",
        "sku",
        "price",
        "quantity",
        "subtotal",
    ]

    readonly_fields = [
        "order",
        "variant",
        "product_name",
        "variant_details",
        "sku",
        "price",
        "quantity",
        "subtotal",
    ]