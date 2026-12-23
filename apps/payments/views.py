from django.conf import settings
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.responses import success_response
from apps.orders.models import Order
from apps.orders.serializers import OrderSerializer
from apps.payments import services
from apps.payments.models import Payment
from apps.payments.serializers import (
    AdminPaymentDetailSerializer,
    AdminPaymentSerializer,
    ApprovePaymentSerializer,
    BkashSubmitSerializer,
    RejectPaymentSerializer,
)


class PaymentConfigView(APIView):
    """Public info the checkout page needs: which methods exist and where to pay."""

    permission_classes = [AllowAny]

    def get(self, request):
        number = settings.BKASH_NUMBER
        return success_response({
            "bkash": {
                "enabled": bool(number),
                "number": number,
                "account_type": settings.BKASH_ACCOUNT_TYPE,
                "payment_window_minutes": settings.BKASH_PAYMENT_WINDOW_MINUTES,
                "max_attempts": settings.BKASH_MAX_ATTEMPTS,
                "instruction": (
                    f"Send the exact order total to {number} "
                    f"({settings.BKASH_ACCOUNT_TYPE}) using bKash, then enter the "
                    "TrxID and the number you sent from."
                ),
            },
            "cod": {"enabled": True},
        })


class BkashSubmitView(APIView):
    """Customer submits the bKash TrxID for one of their own orders."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment"

    def post(self, request, pk):
        serializer = BkashSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.submit_bkash_trx(
            order_id=pk,
            user=request.user,
            trx_id=serializer.validated_data["trx_id"],
            sender_number=serializer.validated_data["sender_number"],
        )
        order = Order.objects.select_related("payment").prefetch_related("items").get(pk=pk)
        return success_response(
            OrderSerializer(order).data,
            "Payment details submitted. We will verify them shortly.",
        )


class AdminPaymentListView(generics.ListAPIView):
    """Admin queue. Default view = payments waiting for a decision."""

    serializer_class = AdminPaymentSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ["status", "method"]
    search_fields = ["trx_id", "sender_number", "order__user__email", "order__shipping_phone"]
    ordering_fields = ["created_at", "submitted_at", "amount"]

    def get_queryset(self):
        return Payment.objects.select_related("order", "order__user", "verified_by")


class AdminPaymentDetailView(generics.RetrieveAPIView):
    serializer_class = AdminPaymentDetailSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return Payment.objects.select_related(
            "order", "order__user", "verified_by"
        ).prefetch_related("events__actor")


class AdminPaymentApproveView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        serializer = ApprovePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = services.approve_payment(
            payment_id=pk,
            admin=request.user,
            amount_received=serializer.validated_data.get("amount_received"),
            note=serializer.validated_data["note"],
        )
        payment = Payment.objects.select_related("order", "order__user", "verified_by").get(pk=payment.pk)
        return success_response(AdminPaymentSerializer(payment).data, "Payment approved.")


class AdminPaymentRejectView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        serializer = RejectPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = services.reject_payment(
            payment_id=pk, admin=request.user, note=serializer.validated_data["note"]
        )
        payment = Payment.objects.select_related("order", "order__user", "verified_by").get(pk=payment.pk)
        return success_response(AdminPaymentSerializer(payment).data, "Payment rejected.")


class AdminCodCollectedView(APIView):
    """Admin confirms the courier handed over the cash for a COD order."""

    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        payment = services.mark_cod_collected(order_id=pk, admin=request.user)
        payment = Payment.objects.select_related("order", "order__user", "verified_by").get(pk=payment.pk)
        return success_response(AdminPaymentSerializer(payment).data, "Cash marked as collected.")
