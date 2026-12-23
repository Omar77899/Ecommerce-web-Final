from django.urls import path

from apps.payments.views import (
    AdminCodCollectedView,
    AdminPaymentApproveView,
    AdminPaymentDetailView,
    AdminPaymentListView,
    AdminPaymentRejectView,
    BkashSubmitView,
    PaymentConfigView,
)

urlpatterns = [
    # Public / customer
    path("payments/config/", PaymentConfigView.as_view(), name="payment-config"),
    path("orders/<int:pk>/payment/bkash/", BkashSubmitView.as_view(), name="payment-bkash-submit"),

    # Admin
    path("admin/payments/", AdminPaymentListView.as_view(), name="admin-payment-list"),
    path("admin/payments/<int:pk>/", AdminPaymentDetailView.as_view(), name="admin-payment-detail"),
    path("admin/payments/<int:pk>/approve/", AdminPaymentApproveView.as_view(), name="admin-payment-approve"),
    path("admin/payments/<int:pk>/reject/", AdminPaymentRejectView.as_view(), name="admin-payment-reject"),
    path("admin/orders/<int:pk>/cod-collected/", AdminCodCollectedView.as_view(), name="admin-cod-collected"),
]
