from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Order
from apps.orders.serializers import (
    OrderSerializer,
    OrderStatusSerializer,
    PlaceOrderSerializer,
)
from apps.orders.services import cancel_order_by_customer, place_order
from apps.notifications.models import Notification
from apps.notifications.services import create_order_notification, notify_after_commit


class PlaceOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        order = place_order(
            user=request.user,
            payment_method=serializer.validated_data["payment_method"],
            address=serializer.validated_data["address"],
            coupon_code=serializer.validated_data.get("coupon_code", ""),
            shipping_method=serializer.validated_data.get("shipping_method"),
        )
        if order is None:
            return Response(
                {"error": "Your cart is empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Emails and websocket pushes run after the response-critical work.
        notify_after_commit(order, Notification.Event.ORDER_PLACED)

        order = Order.objects.select_related("payment").prefetch_related("items").get(pk=order.pk)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class MyOrderListView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("payment")
            .prefetch_related("items")
            .order_by("-created_at")
        )


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.select_related("payment").prefetch_related("items")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(user=self.request.user)


class CancelOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        old_status = order.status

        try:
            order = cancel_order_by_customer(order)
        except ValidationError as exc:
            detail = exc.detail
            message = str(detail[0]) if isinstance(detail, list) else str(detail)
            if message == "This order can no longer be cancelled.":
                message = "Only pending orders can be cancelled."
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)

        from apps.commerce.models import OrderStatusHistory, OrderTrackingEvent
        # The order service records the cancellation in the audit trail.
        notify_after_commit(order, Notification.Event.ORDER_CANCELLED)
        order = Order.objects.select_related("payment").prefetch_related("items").get(pk=order.pk)
        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)


class AdminOrderListView(generics.ListAPIView):
    queryset = (
        Order.objects.select_related("user", "payment")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    serializer_class = OrderSerializer
    permission_classes = [IsAdminUser]


class AdminOrderStatusUpdateView(generics.UpdateAPIView):
    queryset = Order.objects.all()
    serializer_class = OrderStatusSerializer
    permission_classes = [IsAdminUser]
    http_method_names = ["patch"]

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        order = serializer.save()

        if old_status == order.status:
            return
        from apps.commerce.models import OrderStatusHistory, OrderTrackingEvent
        OrderStatusHistory.objects.create(order=order, old_status=old_status, new_status=order.status, changed_by=self.request.user)
        OrderTrackingEvent.objects.create(order=order, status=order.status, description=f"Order status updated to {order.get_status_display()}.", created_by=self.request.user)

        event_by_status = {
            Order.Status.CONFIRMED: Notification.Event.ORDER_CONFIRMED,
            Order.Status.PROCESSING: Notification.Event.ORDER_PROCESSING,
            Order.Status.SHIPPED: Notification.Event.ORDER_SHIPPED,
            Order.Status.DELIVERED: Notification.Event.ORDER_DELIVERED,
            Order.Status.CANCELLED: Notification.Event.ORDER_CANCELLED,
        }
        event = event_by_status.get(order.status)
        if event:
            create_order_notification(order, event)
