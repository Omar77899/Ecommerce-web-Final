"""
JSON versions of Django's 404 and 500 pages, used for URLs that never
reach a DRF view (for example a typo in the path).
"""
from django.http import JsonResponse

from .responses import build_error_body


def json_not_found(request, exception=None):
    return JsonResponse(build_error_body("The requested URL was not found."), status=404)


def json_server_error(request):
    return JsonResponse(
        build_error_body("An unexpected error occurred. Please try again later."),
        status=500,
    )
