"""
Custom exception handler: every error leaves the API in the same shape.

{"success": false, "message": "Validation failed.", "errors": {"field": ["..."]}}
"""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.serializers import as_serializer_error
from rest_framework.views import exception_handler as drf_exception_handler

from .responses import build_error_body, mark_as_enveloped

logger = logging.getLogger("apps.core")


class ConflictError(exceptions.APIException):
    """409: the request is valid but the object's current state forbids it."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This action conflicts with the current state of the resource."
    default_code = "conflict"


def custom_exception_handler(exc, context):
    # Model.full_clean() inside services raises Django's ValidationError.
    # Convert it so it becomes a normal 400 instead of a 500.
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(as_serializer_error(exc))

    response = drf_exception_handler(exc, context)

    if response is None:
        # Not an API exception: a real bug. Log the traceback, hide details.
        logger.exception("Unhandled error in %s", context.get("view"))
        response = Response(
            build_error_body("An unexpected error occurred. Please try again later."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
        return mark_as_enveloped(response)

    response.data = _format_error(exc, response.data)
    # Headers set by DRF (WWW-Authenticate, Retry-After) are kept.
    return mark_as_enveloped(response)


def _format_error(exc, data):
    if isinstance(exc, exceptions.ValidationError):
        errors = data if isinstance(data, dict) else {"non_field_errors": data}
        return build_error_body("Validation failed.", errors)

    # Other DRF errors look like {"detail": "..."}; the text becomes the message.
    if isinstance(data, dict) and "detail" in data:
        return build_error_body(str(data["detail"]))

    return build_error_body("Request failed.", data)
