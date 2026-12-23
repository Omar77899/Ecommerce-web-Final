
from django.urls import path

from .views import *
from .stock_views import StockAdjustmentView, StockHistoryListView


app_name = "products"

urlpatterns = [
    path("stock/adjust/", StockAdjustmentView.as_view(), name="stock-adjust"),
    path("admin/stock/history/", StockHistoryListView.as_view(), name="stock-history"),

    # Categories
    path(
        "categories/",
        CategoryListCreateView.as_view(),
        name="category-list-create"
    ),
    path(
        "categories/<int:pk>/",
        CategoryDetailView.as_view(),
        name="category-detail",
    ),
    # Products
    path(
        "products/",
        ProductListCreateView.as_view(),
        name="product-list-create"
    ),

    path(
        "products/<int:pk>/",
        ProductDetailView.as_view(),
        name="product-detail"
    ),

    # Product Variants
    path(
        "products/<int:product_id>/variants/",
        ProductVariantListCreateView.as_view(),
        name="variant-list-create"
    ),

    path(
        "variants/<int:pk>/",
        ProductVariantDetailView.as_view(),
        name="variant-detail"
    ),
    path(
        "attributes/",
        AttributeListCreateView.as_view(),
        name="attribute-list-create"
    ),

    path(
        "attributes/<int:pk>/",
        AttributeDetailView.as_view(),
        name="attribute-detail"
    ),

    path(
        "categories/<int:category_id>/attributes/",
        CategoryAttributeListCreateView.as_view(),
        name="category-attribute-list-create"
    ),

    path(
        "category-attributes/<int:pk>/",
        CategoryAttributeDetailView.as_view(),
        name="category-attribute-detail"
    ),
    path(
        "products/<int:product_id>/images/",
        ProductImageListCreateView.as_view(),
        name="product-image-list-create"
    ),

    path(
        "images/<int:pk>/",
        ProductImageDetailView.as_view(),
        name="product-image-detail"
    ),
]
