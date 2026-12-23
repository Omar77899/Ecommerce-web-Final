from django.urls import path
from .views import SalesSummaryView, MonthlySalesReportView, BestSellingProductsView, InventorySummaryView
urlpatterns = [
 path("admin/reports/sales/", SalesSummaryView.as_view()),
 path("admin/reports/sales/monthly/", MonthlySalesReportView.as_view()),
 path("admin/reports/products/best-selling/", BestSellingProductsView.as_view()),
 path("admin/reports/inventory/", InventorySummaryView.as_view()),
]
