from django.urls import path

from apps.orders.views import (
    PlaceOrderView,
    MyOrderListView,
    OrderDetailView,
    CancelOrderView,
    AdminOrderListView,
    AdminOrderStatusUpdateView,
)


urlpatterns = [
    # Customer
    path(
        "orders/place/",
        PlaceOrderView.as_view(),
        name="place-order",
    ),

    path(
        "orders/",
        MyOrderListView.as_view(),
        name="my-orders",
    ),

    path(
        "orders/<int:pk>/",
        OrderDetailView.as_view(),
        name="order-detail",
    ),

    path(
        "orders/<int:pk>/cancel/",
        CancelOrderView.as_view(),
        name="cancel-order",
    ),

    # Admin
    path(
        "admin/orders/",
        AdminOrderListView.as_view(),
        name="admin-order-list",
    ),

    path(
        "admin/orders/<int:pk>/status/",
        AdminOrderStatusUpdateView.as_view(),
        name="admin-order-status-update",
    ),
]