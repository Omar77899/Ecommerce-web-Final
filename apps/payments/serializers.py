import re

from django.conf import settings
from rest_framework import serializers

from apps.payments.models import Payment, PaymentEvent
from apps.payments.services import normalize_bd_phone, normalize_trx_id


class PaymentSerializer(serializers.ModelSerializer):
    """What the customer sees about their own payment."""

    attempts_left = serializers.SerializerMethodField()
    can_submit_trx = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "method", "status", "amount", "trx_id", "sender_number",
            "attempts", "attempts_left", "can_submit_trx", "submitted_at",
            "verified_at", "admin_note", "created_at",
        ]
        read_only_fields = fields

    def get_attempts_left(self, obj):
        if obj.method != Payment.Method.BKASH:
            return None
        return max(settings.BKASH_MAX_ATTEMPTS - obj.attempts, 0)

    def get_can_submit_trx(self, obj):
        return (
            obj.method == Payment.Method.BKASH
            and obj.status in (Payment.Status.AWAITING_TRX, Payment.Status.REJECTED)
            and obj.attempts < settings.BKASH_MAX_ATTEMPTS
        )


class PaymentEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = PaymentEvent
        fields = ["id", "action", "actor", "trx_id", "note", "created_at"]
        read_only_fields = fields

    def get_actor(self, obj):
        return obj.actor.email if obj.actor_id else None


class AdminPaymentSerializer(PaymentSerializer):
    """Admin list/detail: payment plus the order and customer context."""

    order_id = serializers.IntegerField(read_only=True)
    order_number = serializers.UUIDField(source="order.order_number", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)
    order_total = serializers.DecimalField(
        source="order.total_amount", max_digits=12, decimal_places=2, read_only=True
    )
    customer_email = serializers.EmailField(source="order.user.email", read_only=True)
    customer_name = serializers.CharField(source="order.shipping_full_name", read_only=True)
    customer_phone = serializers.CharField(source="order.shipping_phone", read_only=True)
    verified_by = serializers.SerializerMethodField()

    class Meta(PaymentSerializer.Meta):
        fields = PaymentSerializer.Meta.fields + [
            "order_id", "order_number", "order_status", "order_total",
            "customer_email", "customer_name", "customer_phone",
            "amount_received", "verified_by",
        ]
        read_only_fields = fields

    def get_verified_by(self, obj):
        return obj.verified_by.email if obj.verified_by_id else None


class AdminPaymentDetailSerializer(AdminPaymentSerializer):
    events = PaymentEventSerializer(many=True, read_only=True)

    class Meta(AdminPaymentSerializer.Meta):
        fields = AdminPaymentSerializer.Meta.fields + ["events"]
        read_only_fields = fields


class BkashSubmitSerializer(serializers.Serializer):
    trx_id = serializers.CharField(max_length=30)
    sender_number = serializers.CharField(max_length=20)

    def validate_trx_id(self, value):
        value = normalize_trx_id(value)
        if not re.match(settings.BKASH_TRX_REGEX, value):
            raise serializers.ValidationError(
                "Invalid TrxID. Copy it exactly from your bKash message "
                "(letters and numbers, for example 9A1B2C3D4E)."
            )
        return value

    def validate_sender_number(self, value):
        phone = normalize_bd_phone(value)
        if not phone:
            raise serializers.ValidationError(
                "Enter the bKash number you sent money from (01XXXXXXXXX)."
            )
        return phone


class ApprovePaymentSerializer(serializers.Serializer):
    amount_received = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, min_value=0
    )
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class RejectPaymentSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
