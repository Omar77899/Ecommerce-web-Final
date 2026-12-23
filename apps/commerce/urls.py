from django.urls import path
from . import views
urlpatterns = [
 path("wishlist/", views.WishlistListCreateView.as_view()),
 path("wishlist/<int:pk>/", views.WishlistDeleteView.as_view()),
 path("products/<int:product_id>/reviews/", views.ProductReviewListCreateView.as_view()),
 path("admin/reviews/", views.ReviewModerationView.as_view()),
 path("admin/reviews/<int:pk>/moderate/", views.ReviewModerateDetailView.as_view()),
 path("shipping-methods/", views.ShippingMethodListView.as_view()),
 path("admin/shipping-methods/", views.AdminShippingMethodListCreateView.as_view()),
 path("admin/shipping-methods/<int:pk>/", views.AdminShippingMethodDetailView.as_view()),
 path("admin/coupons/", views.AdminCouponListCreateView.as_view()),
 path("admin/coupons/<int:pk>/", views.AdminCouponDetailView.as_view()),
 path("coupons/validate/", views.CouponValidateView.as_view()),
 path("returns/", views.ReturnRequestListCreateView.as_view()),
 path("admin/returns/", views.AdminReturnListView.as_view()),
 path("admin/returns/<int:pk>/", views.AdminReturnUpdateView.as_view()),
 path("orders/<int:order_id>/tracking/", views.CustomerOrderTrackingView.as_view()),
 path("admin/orders/<int:order_id>/tracking/", views.AdminOrderTrackingCreateView.as_view()),
 path("orders/<int:order_id>/status-history/", views.CustomerOrderStatusHistoryView.as_view()),
 path("admin/inventory/low-stock/", views.AdminLowStockAlertView.as_view()),
 path("admin/inventory/low-stock-settings/", views.AdminLowStockSettingView.as_view()),
 path("admin/inventory/low-stock-settings/<int:pk>/", views.AdminLowStockSettingDetailView.as_view()),
]
