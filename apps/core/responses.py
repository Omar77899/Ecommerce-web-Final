"""
Helpers that build the standard API response body.

Success: {"success": true,  "message": "...", "data": ...}
Error:   {"success": false, "message": "...", "errors": ...}
"""
from rest_framework import status as http_status
from rest_framework.response import Response


def build_success_body(data=None, message=""):
    return {"success": True, "message": message, "data": data}


def build_error_body(message, errors=None):
    return {"success": False, "message": message, "errors": errors}


def mark_as_enveloped(response):
    """Tell EnvelopeJSONRenderer this body is already in the final format."""
    response.is_enveloped = True
    return response


def success_response(data=None, message="", status=http_status.HTTP_200_OK, headers=None):
    """
    Use in views when you want a custom message, e.g.
        return success_response(order_data, "Order placed successfully.", status=201)
    Views that return a plain Response(data) are wrapped automatically
    with an empty message.
    """
    response = Response(build_success_body(data, message), status=status, headers=headers)
    return mark_as_enveloped(response)
