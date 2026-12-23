"""
Small throw-away views used only by core tests, so core can be tested
without any business app.
"""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.urls import path
from rest_framework import exceptions, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.core.exceptions import ConflictError
from apps.core.pagination import StandardResultsPagination
from apps.core.responses import success_response


class PublicView(APIView):
    permission_classes = [AllowAny]


class PlainDataView(PublicView):
    def get(self, request):
        return Response({"value": 42})


class CustomMessageView(PublicView):
    def post(self, request):
        return success_response({"id": 1}, "Created successfully.", status=status.HTTP_201_CREATED)


class NoContentView(PublicView):
    def delete(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class PaginatedView(PublicView):
    def get(self, request):
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(list(range(1, 46)), request, view=self)
        return paginator.get_paginated_response(page)


class ErrorView(PublicView):
    """?kind=<name> chooses which error to raise."""

    def get(self, request):
        kind = request.query_params.get("kind")
        if kind == "field_validation":
            raise exceptions.ValidationError({"quantity": ["Only 3 items left in stock."]})
        if kind == "list_validation":
            raise exceptions.ValidationError("Cart is empty.")
        if kind == "django_validation":
            raise DjangoValidationError({"price": ["Price must be positive."]})
        if kind == "not_found":
            raise exceptions.NotFound("Order not found.")
        if kind == "conflict":
            raise ConflictError("Only pending orders can be cancelled.")
        if kind == "crash":
            raise ZeroDivisionError("secret internal detail")
        return Response({"ok": True})

    def post(self, request):
        return Response({"received": request.data})


class ProtectedView(APIView):
    # Uses the default permission from settings (IsAuthenticated).
    def get(self, request):
        return Response({"user_id": request.user.id})


class OneRequestPerMinuteThrottle(AnonRateThrottle):
    rate = "1/minute"
    scope = "core-test"


class ThrottledView(PublicView):
    throttle_classes = [OneRequestPerMinuteThrottle]

    def get(self, request):
        return Response({"ok": True})


urlpatterns = [
    path("plain/", PlainDataView.as_view()),
    path("custom-message/", CustomMessageView.as_view()),
    path("no-content/", NoContentView.as_view()),
    path("paginated/", PaginatedView.as_view()),
    path("errors/", ErrorView.as_view()),
    path("protected/", ProtectedView.as_view()),
    path("throttled/", ThrottledView.as_view()),
]
