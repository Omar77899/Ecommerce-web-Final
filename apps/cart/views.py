from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.models import Cart, CartItem
from apps.products.services import get_available_stock

from apps.cart.serializers import (
    CartSerializer,
    CartItemSerializer,
    AddToCartSerializer,
)


class CartView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        serializer = CartSerializer(cart)

        return Response(serializer.data)


class AddToCartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        variant = serializer.validated_data["variant"]
        quantity = serializer.validated_data["quantity"]

        with transaction.atomic():
            cart, created = Cart.objects.get_or_create(user=request.user)
            cart_item = CartItem.objects.filter(cart=cart, variant=variant).first()
            new_quantity = quantity + (cart_item.quantity if cart_item else 0)
            available = get_available_stock(variant)
            if new_quantity > available:
                return Response({
                    "error": "Insufficient available stock.",
                    "available": available,
                    "requested": new_quantity,
                }, status=status.HTTP_400_BAD_REQUEST)

            if cart_item:
                cart_item.quantity = new_quantity
                cart_item.save(update_fields=["quantity", "updated_at"])
            else:
                CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)

        return Response(
            {
                "message": "Product added to cart successfully.",
                "cart": CartSerializer(cart).data,
            },
            status=status.HTTP_200_OK,
        )


class CartItemUpdateView(generics.UpdateAPIView):
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["patch", "put", "head", "options"]

    def get_queryset(self):
        return CartItem.objects.filter(
            cart__user=self.request.user
        ).select_related(
            "variant",
            "variant__product",
        )


class CartItemDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CartItem.objects.filter(
            cart__user=self.request.user
        )

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        item.delete()

        return Response(
            {"message": "Cart item removed successfully."},
            status=status.HTTP_200_OK,
        )


class ClearCartView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        cart = get_object_or_404(
            Cart,
            user=request.user,
        )

        cart.items.all().delete()

        return Response(
            {"message": "Cart cleared successfully."},
            status=status.HTTP_200_OK,
        )