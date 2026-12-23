from django.urls import path

from apps.cart.views import (
    CartView,
    AddToCartView,
    CartItemUpdateView,
    CartItemDeleteView,
    ClearCartView,
)

urlpatterns = [
    path("cart/", CartView.as_view(), name="cart-detail"),
    path("cart/items/", AddToCartView.as_view(), name="cart-add"),
    path("cart/items/<int:pk>/", CartItemUpdateView.as_view(), name="cart-item-update"),
    path("cart/items/<int:pk>/delete/", CartItemDeleteView.as_view(), name="cart-item-delete"),
    path("cart/clear/", ClearCartView.as_view(), name="cart-clear"),
]