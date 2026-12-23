from django.contrib import admin
from .models import *
for model in [WishlistItem, ProductReview, Coupon, ShippingMethod, OrderStatusHistory, OrderTrackingEvent, ReturnRequest, LowStockSetting]:
    admin.site.register(model)
