from datetime import timedelta
from decimal import Decimal
from django.db.models import Sum, Count
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.orders.models import Order, OrderItem
from apps.products.models import ProductVariant
from apps.commerce.models import LowStockSetting

class SalesSummaryView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        start = request.query_params.get("start_date")
        end = request.query_params.get("end_date")
        qs = Order.objects.filter(payment_status=Order.PaymentStatus.PAID)
        if start: qs = qs.filter(created_at__date__gte=start)
        if end: qs = qs.filter(created_at__date__lte=end)
        totals = qs.aggregate(order_count=Count("id"), revenue=Sum("total_amount"))
        daily = list(qs.annotate(period=TruncDate("created_at")).values("period").annotate(orders=Count("id"), revenue=Sum("total_amount")).order_by("period"))
        return Response({"filters": {"start_date": start, "end_date": end}, "order_count": totals["order_count"] or 0, "revenue": str(totals["revenue"] or Decimal("0.00")), "daily": [{"date": x["period"], "orders": x["orders"], "revenue": str(x["revenue"] or 0)} for x in daily]})

class MonthlySalesReportView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        qs = Order.objects.filter(payment_status=Order.PaymentStatus.PAID).annotate(month=TruncMonth("created_at")).values("month").annotate(orders=Count("id"), revenue=Sum("total_amount")).order_by("month")
        return Response([{"month": x["month"], "orders": x["orders"], "revenue": str(x["revenue"] or 0)} for x in qs])

class BestSellingProductsView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        rows = OrderItem.objects.filter(order__payment_status=Order.PaymentStatus.PAID).values("product_name", "sku").annotate(units_sold=Sum("quantity"), revenue=Sum("subtotal")).order_by("-units_sold")[:50]
        return Response([{**x, "revenue": str(x["revenue"] or 0)} for x in rows])

class InventorySummaryView(APIView):
    permission_classes = [IsAdminUser]
    def get(self, request):
        variants = ProductVariant.objects.filter(is_active=True).select_related("product")
        low = LowStockSetting.objects.filter(is_active=True).select_related("variant")
        low_map = {x.variant_id: x.threshold for x in low}
        low_count = sum(1 for x in variants if x.stock <= low_map.get(x.pk, 5))
        return Response({"active_variants": variants.count(), "physical_units": sum(x.stock for x in variants), "low_stock_variants": low_count})
