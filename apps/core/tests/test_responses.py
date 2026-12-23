from django.core.cache import cache
from django.test import override_settings
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory, APITestCase

from apps.core.pagination import StandardResultsPagination


@override_settings(ROOT_URLCONF="apps.core.tests.urls")
class EnvelopeRendererTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters

    def test_plain_response_is_wrapped(self):
        response = self.client.get("/plain/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"success": True, "message": "", "data": {"value": 42}})

    def test_success_response_keeps_message_and_status(self):
        response = self.client.post("/custom-message/", {})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json(),
            {"success": True, "message": "Created successfully.", "data": {"id": 1}},
        )

    def test_success_response_is_not_wrapped_twice(self):
        body = self.client.post("/custom-message/", {}).json()
        self.assertNotIn("success", body["data"])

    def test_204_has_empty_body(self):
        response = self.client.delete("/no-content/")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_content_type_is_json(self):
        response = self.client.get("/plain/")
        self.assertEqual(response["Content-Type"], "application/json")


@override_settings(ROOT_URLCONF="apps.core.tests.urls")
class PaginationTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_default_page(self):
        body = self.client.get("/paginated/").json()
        data = body["data"]
        self.assertTrue(body["success"])
        self.assertEqual(data["count"], 45)
        self.assertEqual(data["total_pages"], 3)
        self.assertEqual(data["current_page"], 1)
        self.assertEqual(len(data["results"]), 20)
        self.assertIsNone(data["previous"])
        self.assertIn("page=2", data["next"])

    def test_custom_page_size_and_last_page(self):
        data = self.client.get("/paginated/?page=3&page_size=20").json()["data"]
        self.assertEqual(data["results"], list(range(41, 46)))
        self.assertIsNone(data["next"])

    def test_client_can_choose_page_size(self):
        data = self.client.get("/paginated/?page_size=5").json()["data"]
        self.assertEqual(data["total_pages"], 9)

    def test_page_size_is_capped_at_100(self):
        paginator = StandardResultsPagination()
        request = Request(APIRequestFactory().get("/", {"page_size": 1000}))
        self.assertEqual(paginator.get_page_size(request), 100)

    def test_invalid_page_returns_404_envelope(self):
        response = self.client.get("/paginated/?page=99")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()["success"])
        self.assertEqual(response.json()["message"], "Invalid page.")
