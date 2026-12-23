from django.conf import settings
from rest_framework import serializers

from apps.accounts.models import Address
from apps.orders.models import Order, OrderItem
from apps.payments.serializers import PaymentSerializer


class OrderItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "variant",
            "product_name",
            "variant_details",
            "sku",
            "price",
            "quantity",
            "subtotal",
        ]


class OrderSerializer(serializers.ModelSerializer):

    items = OrderItemSerializer(many=True, read_only=True)
    # null for orders placed before payment methods existed
    payment = PaymentSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "total_amount",
            "subtotal_amount",
            "shipping_charge",
            "discount_amount",
            "coupon_code",
            "shipping_method_name",
            "payment_status",
            "payment_method",
            "payment",
            "reservation_status",
            "reservation_expires_at",
            "shipping_full_name",
            "shipping_phone",
            "shipping_address_line",
            "shipping_city",
            "shipping_postal_code",
            "items",
            "created_at",
            "updated_at",
        ]


class PlaceOrderSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices)
    address_id = serializers.IntegerField()
    coupon_code = serializers.CharField(required=False, allow_blank=True, max_length=40)
    shipping_method_id = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        user = self.context["request"].user
        try:
            attrs["address"] = Address.objects.get(pk=attrs["address_id"], user=user)
        except Address.DoesNotExist:
            raise serializers.ValidationError({"address_id": ["Address not found."]})

        if attrs.get("shipping_method_id"):
            from apps.commerce.models import ShippingMethod
            try:
                attrs["shipping_method"] = ShippingMethod.objects.get(pk=attrs["shipping_method_id"], is_active=True)
            except ShippingMethod.DoesNotExist:
                raise serializers.ValidationError({"shipping_method_id": ["Shipping method not found or inactive."]})
        else:
            attrs["shipping_method"] = None
        attrs["coupon_code"] = (attrs.get("coupon_code") or "").strip().upper()
        if attrs["payment_method"] == Order.PaymentMethod.COD:
            if not user.is_verified:
                raise serializers.ValidationError({
                    "payment_method": ["Verify your account to use Cash on Delivery."]
                })
            open_cod = Order.objects.filter(
                user=user,
                payment_method=Order.PaymentMethod.COD,
                payment__status="cod_pending",
            ).exclude(status__in=[Order.Status.CANCELLED, Order.Status.EXPIRED]).count()
            if open_cod >= settings.COD_MAX_ACTIVE_ORDERS:
                raise serializers.ValidationError({
                    "payment_method": [
                        "You already have the maximum number of open Cash on Delivery orders."
                    ]
                })
        elif not settings.BKASH_NUMBER:
            raise serializers.ValidationError({
                "payment_method": ["bKash payment is not available right now."]
            })
        return attrs


class OrderStatusSerializer(serializers.ModelSerializer):

    class Meta:
        model = Order
        fields = ["status"]

    def validate_status(self, value):
        order = self.instance
        if value in [Order.Status.CONFIRMED, Order.Status.CANCELLED, Order.Status.EXPIRED]:
            raise serializers.ValidationError(
                "This status is managed by the payment/reservation workflow."
            )
        # COD orders are fulfilled before the cash is collected.
        is_cod = order and order.payment_method == Order.PaymentMethod.COD
        if order and not is_cod and order.payment_status != Order.PaymentStatus.PAID:
            raise serializers.ValidationError(
                "An unpaid order cannot move to fulfillment."
            )
        return value
