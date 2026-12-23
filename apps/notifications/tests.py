from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.notifications.models import Notification

User = get_user_model()


class NotificationAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="customer@example.com",
            password="Testpass123!",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.notification = Notification.objects.create(
            user=self.user,
            event=Notification.Event.ORDER_PLACED,
            title="Order placed",
            message="Your order has been placed.",
        )

    def test_list_own_notifications(self):
        response = self.client.get("/api/v1/notifications/")
        self.assertEqual(response.status_code, 200)

    def test_mark_notification_read(self):
        response = self.client.patch(
            f"/api/v1/notifications/{self.notification.id}/read/"
        )
        self.assertEqual(response.status_code, 200)
        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_unread_count(self):
        response = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(response.status_code, 200)
