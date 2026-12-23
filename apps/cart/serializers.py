from rest_framework import serializers

from apps.cart.models import Cart, CartItem
from apps.products.models import ProductVariant
from apps.products.services import get_available_stock


class AddToCartSerializer(serializers.Serializer):
    variant = serializers.PrimaryKeyRelatedField(
        queryset=ProductVariant.objects.filter(
            is_active=True,
            product__status="active",
        )
    )
    quantity = serializers.IntegerField(
        min_value=1,
        default=1,
    )


class CartItemSerializer(serializers.ModelSerializer):
    variant_name = serializers.CharField(
        source="variant.product.name",
        read_only=True,
    )

    variant_price = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            "id",
            "variant",
            "variant_name",
            "variant_price",
            "quantity",
            "subtotal",
        ]
        read_only_fields = [
            "id",
            "variant",
            "variant_name",
            "variant_price",
            "subtotal",
        ]

    def get_variant_price(self, obj):
        price = obj.variant.price

        if price is None:
            price = obj.variant.product.price

        return price

    def get_subtotal(self, obj):
        return self.get_variant_price(obj) * obj.quantity

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1.")
        variant = self.instance.variant if self.instance else None
        if variant and value > get_available_stock(variant):
            raise serializers.ValidationError("Requested quantity exceeds available stock.")
        return value


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = [
            "id",
            "items",
            "total_price",
            "created_at",
            "updated_at",
        ]

    def get_total_price(self, obj):
        total = 0

        for item in obj.items.all():
            price = item.variant.price

            if price is None:
                price = item.variant.product.price

            total += price * item.quantity

        return total