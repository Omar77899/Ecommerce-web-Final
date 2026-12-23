from django.db import transaction
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from apps.orders.models import Order
from apps.products.models import Product
from .models import *
from .serializers import *

class WishlistListCreateView(generics.ListCreateAPIView):
    serializer_class = WishlistSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return WishlistItem.objects.filter(user=self.request.user).select_related("product")
    def perform_create(self, serializer):
        product = get_object_or_404(Product, pk=serializer.validated_data["product"].pk, status="active", category__is_active=True)
        serializer.save(user=self.request.user, product=product)

class WishlistDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return WishlistItem.objects.filter(user=self.request.user)

class ProductReviewListCreateView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return ProductReview.objects.filter(product_id=self.kwargs["product_id"], is_approved=True).select_related("user")
    def perform_create(self, serializer):
        product = get_object_or_404(Product, pk=self.kwargs["product_id"], status="active")
        eligible = Order.objects.filter(user=self.request.user, status=Order.Status.DELIVERED, items__variant__product=product).exists()
        if not eligible: raise ValidationError("Only customers who received this product can review it.")
        serializer.save(user=self.request.user, product=product)

class ReviewModerationView(generics.ListAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [IsAdminUser]
    queryset = ProductReview.objects.all().select_related("user", "product")

class ReviewModerateDetailView(APIView):
    permission_classes = [IsAdminUser]
    def patch(self, request, pk):
        review = get_object_or_404(ProductReview, pk=pk)
        review.is_approved = bool(request.data.get("is_approved", review.is_approved))
        review.save(update_fields=["is_approved", "updated_at"])
        return Response(ReviewSerializer(review).data)

class ShippingMethodListView(generics.ListAPIView):
    serializer_class = ShippingMethodSerializer
    permission_classes = [AllowAny]
    queryset = ShippingMethod.objects.filter(is_active=True)

class AdminShippingMethodListCreateView(generics.ListCreateAPIView):
    serializer_class = ShippingMethodSerializer
    permission_classes = [IsAdminUser]
    queryset = ShippingMethod.objects.all()

class AdminShippingMethodDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ShippingMethodSerializer
    permission_classes = [IsAdminUser]
    queryset = ShippingMethod.objects.all()

class AdminCouponListCreateView(generics.ListCreateAPIView):
    serializer_class = CouponSerializer
    permission_classes = [IsAdminUser]
    queryset = Coupon.objects.all()

class AdminCouponDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CouponSerializer
    permission_classes = [IsAdminUser]
    queryset = Coupon.objects.all()

class CouponValidateView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        code = str(request.data.get("code", "")).strip().upper()
        amount = request.data.get("order_amount")
        if not code or amount is None: raise ValidationError({"detail": "code and order_amount are required."})
        try: amount = __import__("decimal").Decimal(str(amount))
        except Exception: raise ValidationError({"order_amount": "Enter a valid amount."})
        if amount < 0: raise ValidationError({"order_amount": "Amount cannot be negative."})
        coupon = get_object_or_404(Coupon, code=code, is_active=True)
        now = timezone.now()
        if now < coupon.starts_at or now >= coupon.expires_at: raise ValidationError("Coupon is not currently valid.")
        if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit: raise ValidationError("Coupon usage limit reached.")
        if amount < coupon.minimum_order_amount: raise ValidationError("Minimum order amount not reached.")
        discount = coupon.calculate_discount(amount)
        return Response({"code": coupon.code, "discount_amount": str(discount), "payable_before_shipping": str(amount-discount)})

class ReturnRequestListCreateView(generics.ListCreateAPIView):
    serializer_class = ReturnRequestSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return ReturnRequest.objects.filter(user=self.request.user).select_related("order")
    def perform_create(self, serializer):
        order = get_object_or_404(Order, pk=serializer.validated_data["order"].pk, user=self.request.user, status=Order.Status.DELIVERED)
        if order.payment_status != Order.PaymentStatus.PAID: raise ValidationError("Only paid, delivered orders can be returned.")
        serializer.save(user=self.request.user, order=order)

class AdminReturnListView(generics.ListAPIView):
    serializer_class = ReturnRequestSerializer
    permission_classes = [IsAdminUser]
    queryset = ReturnRequest.objects.all().select_related("order", "user")

class AdminReturnUpdateView(generics.UpdateAPIView):
    serializer_class = ReturnAdminSerializer
    permission_classes = [IsAdminUser]
    queryset = ReturnRequest.objects.all()
    http_method_names = ["patch"]
    def perform_update(self, serializer): serializer.save(reviewed_by=self.request.user)

class CustomerOrderTrackingView(generics.ListAPIView):
    serializer_class = TrackingSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        order = get_object_or_404(Order, pk=self.kwargs["order_id"], user=self.request.user)
        return order.tracking_events.filter(is_customer_visible=True)

class AdminOrderTrackingCreateView(generics.CreateAPIView):
    serializer_class = TrackingCreateSerializer
    permission_classes = [IsAdminUser]
    def perform_create(self, serializer):
        order = get_object_or_404(Order, pk=self.kwargs["order_id"])
        serializer.save(order=order, created_by=self.request.user)

class CustomerOrderStatusHistoryView(generics.ListAPIView):
    serializer_class = StatusHistorySerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        order = get_object_or_404(Order, pk=self.kwargs["order_id"], user=self.request.user)
        return order.status_history.all()

class AdminLowStockAlertView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        settings = LowStockSetting.objects.filter(is_active=True).select_related("variant", "variant__product")
        data = [{"variant_id": x.variant_id, "sku": x.variant.sku, "product": x.variant.product.name, "stock": x.variant.stock, "threshold": x.threshold} for x in settings if x.variant.stock <= x.threshold]
        return Response({"count": len(data), "results": data})

class AdminLowStockSettingView(generics.ListCreateAPIView):
    serializer_class = LowStockSettingSerializer
    permission_classes = [IsAdminUser]
    queryset = LowStockSetting.objects.all().select_related("variant")

class AdminLowStockSettingDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = LowStockSettingSerializer
    permission_classes = [IsAdminUser]
    queryset = LowStockSetting.objects.all().select_related("variant")
