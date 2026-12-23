from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.products.models import ProductVariant, StockHistory
from apps.products.services import adjust_stock, get_available_stock
from apps.products.stock_serializers import StockAdjustmentSerializer


class StockAdjustmentView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request):
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        movement = (
            StockHistory.MovementType.IN if data["change"] > 0
            else StockHistory.MovementType.OUT
        )
        try:
            variant = adjust_stock(
                variant_id=data["variant"],
                quantity=data["change"],
                movement_type=movement,
                note=data.get("note", ""),
            )
        except ProductVariant.DoesNotExist:
            return Response({"error": "Variant not found."}, status=404)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=400)
        return Response({
            "variant": variant.pk,
            "sku": variant.sku,
            "physical_stock": variant.stock,
            "available_stock": get_available_stock(variant),
        }, status=status.HTTP_200_OK)

class StockHistoryListView(APIView):
    """Admin-only, read-only inventory audit history."""
    permission_classes = [IsAdminUser]

    def get(self, request):
        from rest_framework.pagination import PageNumberPagination
        queryset = StockHistory.objects.select_related("variant", "variant__product").order_by("-created_at")
        variant_id = request.query_params.get("variant")
        if variant_id:
            queryset = queryset.filter(variant_id=variant_id)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = [{
            "id": row.pk, "variant": row.variant_id, "sku": row.variant.sku,
            "product": row.variant.product.name, "movement_type": row.movement_type,
            "quantity": row.quantity, "previous_stock": row.previous_stock,
            "new_stock": row.new_stock, "note": row.note, "created_at": row.created_at,
        } for row in page]
        return paginator.get_paginated_response(data)
