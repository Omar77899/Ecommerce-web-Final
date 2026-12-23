"""Checks that settings, JWT, URLs and Swagger are wired correctly."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken


class SettingsTests(TestCase):
    def test_database_is_sqlite_with_immediate_transactions(self):
        db = settings.DATABASES["default"]
        self.assertEqual(db["ENGINE"], "django.db.backends.sqlite3")
        self.assertEqual(db["OPTIONS"]["transaction_mode"], "IMMEDIATE")

    def test_secure_api_defaults(self):
        drf = settings.REST_FRAMEWORK
        self.assertEqual(
            drf["DEFAULT_PERMISSION_CLASSES"], ["rest_framework.permissions.IsAuthenticated"]
        )
        self.assertEqual(
            drf["DEFAULT_AUTHENTICATION_CLASSES"],
            ["rest_framework_simplejwt.authentication.JWTAuthentication"],
        )
        self.assertEqual(drf["DEFAULT_PARSER_CLASSES"], ["rest_framework.parsers.JSONParser"])
        self.assertEqual(drf["EXCEPTION_HANDLER"], "apps.core.exceptions.custom_exception_handler")

    def test_jwt_rotation_enabled(self):
        jwt = settings.SIMPLE_JWT
        self.assertTrue(jwt["ROTATE_REFRESH_TOKENS"])
        self.assertTrue(jwt["BLACKLIST_AFTER_ROTATION"])
        self.assertEqual(jwt["AUTH_HEADER_TYPES"], ("Bearer",))

    def test_all_six_apps_installed(self):
        for app in ["core", "accounts", "products", "cart", "orders", "notifications"]:
            self.assertIn(f"apps.{app}", settings.INSTALLED_APPS)


@override_settings(ROOT_URLCONF="apps.core.tests.urls")
class JWTAuthenticationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            email="tester@example.com", password="Str0ng!Pass"
        )

    def test_missing_token_returns_401_envelope(self):
        response = self.client.get("/protected/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json(),
            {
                "success": False,
                "message": "Authentication credentials were not provided.",
                "errors": None,
            },
        )
        self.assertIn("Bearer", response["WWW-Authenticate"])

    def test_valid_access_token_is_accepted(self):
        access = str(RefreshToken.for_user(self.user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.get("/protected/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], {"user_id": self.user.id})

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        response = self.client.get("/protected/")
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["success"])

    def test_expired_token_is_rejected(self):
        token = AccessToken.for_user(self.user)
        token.set_exp(lifetime=-timedelta(seconds=1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/protected/")
        self.assertEqual(response.status_code, 401)


class ProjectURLTests(APITestCase):
    """Uses the real config.urls."""

    def setUp(self):
        cache.clear()

    def test_openapi_schema_is_served_unwrapped(self):
        response = self.client.get("/api/v1/schema/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.decode().startswith("openapi:"))

    def test_openapi_schema_as_json(self):
        response = self.client.get("/api/v1/schema/?format=json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema["info"]["title"], "E-commerce REST API")
        self.assertEqual(schema["info"]["version"], "1.0.0")
        # The jwtAuth security scheme appears once the first protected
        # endpoint exists (Step 3); there are no endpoints yet.

    def test_swagger_ui_page(self):
        response = self.client.get("/api/v1/docs/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"swagger-ui", response.content)

    def test_unknown_url_returns_json_404(self):
        response = self.client.get("/api/v1/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertFalse(response.json()["success"])

    def test_admin_login_page_available(self):
        response = self.client.get("/admin/login/")
        self.assertEqual(response.status_code, 200)
