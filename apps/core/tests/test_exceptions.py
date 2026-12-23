from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase


@override_settings(ROOT_URLCONF="apps.core.tests.urls")
class ExceptionHandlerTests(APITestCase):
    def setUp(self):
        cache.clear()

    def get_error(self, kind):
        return self.client.get(f"/errors/?kind={kind}")

    def test_field_validation_error(self):
        response = self.get_error("field_validation")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {
                "success": False,
                "message": "Validation failed.",
                "errors": {"quantity": ["Only 3 items left in stock."]},
            },
        )

    def test_list_validation_error_goes_to_non_field_errors(self):
        body = self.get_error("list_validation").json()
        self.assertEqual(body["errors"], {"non_field_errors": ["Cart is empty."]})

    def test_django_validation_error_becomes_400(self):
        response = self.get_error("django_validation")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["errors"], {"price": ["Price must be positive."]})

    def test_not_found_uses_detail_as_message(self):
        response = self.get_error("not_found")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(), {"success": False, "message": "Order not found.", "errors": None}
        )

    def test_conflict_error(self):
        response = self.get_error("conflict")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["message"], "Only pending orders can be cancelled.")

    def test_unhandled_error_returns_500_without_leaking_details(self):
        with self.assertLogs("apps.core", level="ERROR"):
            response = self.get_error("crash")
        self.assertEqual(response.status_code, 500)
        body = response.json()
        self.assertFalse(body["success"])
        self.assertNotIn("secret internal detail", response.content.decode())

    def test_malformed_json_returns_400(self):
        response = self.client.post(
            "/errors/", data="{bad json", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertIn("JSON parse error", response.json()["message"])

    def test_non_json_body_is_rejected(self):
        response = self.client.post("/errors/", data="a=1", content_type="text/plain")
        self.assertEqual(response.status_code, 415)
        self.assertFalse(response.json()["success"])

    def test_method_not_allowed(self):
        response = self.client.put("/errors/", {})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["message"], 'Method "PUT" not allowed.')

    def test_throttled_request_keeps_retry_after_header(self):
        self.client.get("/throttled/")
        response = self.client.get("/throttled/")
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response)
        self.assertFalse(response.json()["success"])
