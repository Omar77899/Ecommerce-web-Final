from rest_framework import status as http_status
from rest_framework.renderers import JSONRenderer

from .responses import build_error_body, build_success_body


class EnvelopeJSONRenderer(JSONRenderer):
    """
    Wraps every JSON response in the standard envelope.

    - Bodies built by success_response() or the exception handler are
      already enveloped and pass through unchanged.
    - Any other body is wrapped: data goes under "data" and success is
      decided by the status code.
    - 204 No Content keeps an empty body, as HTTP requires.
    """

    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = (renderer_context or {}).get("response")

        if response is None:
            return super().render(data, accepted_media_type, renderer_context)

        if response.status_code == http_status.HTTP_204_NO_CONTENT:
            return b""

        if not getattr(response, "is_enveloped", False):
            if response.status_code >= 400:
                data = build_error_body("Request failed.", data)
            else:
                data = build_success_body(data)

        return super().render(data, accepted_media_type, renderer_context)
