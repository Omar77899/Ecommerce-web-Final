from rest_framework import serializers
from apps.products.models import Product
from .models import WishlistItem, ProductReview, Coupon, ShippingMethod, ReturnRequest, OrderTrackingEvent, OrderStatusHistory, LowStockSetting

class WishlistSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = WishlistItem
        fields = ["id", "product", "product_name", "created_at"]
        read_only_fields = ["id", "created_at"]

class ReviewSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    class Meta:
        model = ProductReview
        fields = ["id", "product", "user_email", "rating", "title", "comment", "is_approved", "created_at"]
        read_only_fields = ["id", "product", "user_email", "is_approved", "created_at"]

class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = "__all__"
        read_only_fields = ["used_count", "created_at", "updated_at"]

    def validate_code(self, value):
        return value.strip().upper()

    def validate(self, attrs):
        discount_type = attrs.get("discount_type", getattr(self.instance, "discount_type", None))
        value = attrs.get("value", getattr(self.instance, "value", None))
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        expires_at = attrs.get("expires_at", getattr(self.instance, "expires_at", None))
        if discount_type == Coupon.DiscountType.PERCENT and value is not None and value > 100:
            raise serializers.ValidationError({"value": "Percentage discount cannot exceed 100."})
        if starts_at and expires_at and expires_at <= starts_at:
            raise serializers.ValidationError({"expires_at": "Expiry must be after start time."})
        return attrs

class ShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShippingMethod
        fields = "__all__"

class ReturnRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnRequest
        fields = ["id", "order", "reason", "status", "admin_note", "refund_amount", "created_at"]
        read_only_fields = ["id", "status", "admin_note", "refund_amount", "created_at"]

class ReturnAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnRequest
        fields = "__all__"
        read_only_fields = ["user", "order", "reason", "created_at", "updated_at"]

class TrackingSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderTrackingEvent
        fields = ["id", "status", "location", "description", "created_at"]

class TrackingCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderTrackingEvent
        fields = ["status", "location", "description", "is_customer_visible"]

class StatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["old_status", "new_status", "note", "created_at"]

class LowStockSettingSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    current_stock = serializers.IntegerField(source="variant.stock", read_only=True)
    class Meta:
        model = LowStockSetting
        fields = ["id", "variant", "sku", "current_stock", "threshold", "is_active"]
