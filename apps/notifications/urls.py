from django.urls import path

from apps.notifications.views import (
    EmailLogListView,
    MarkAllNotificationsReadView,
    MarkNotificationReadView,
    NotificationDetailView,
    NotificationListView,
    UnreadNotificationCountView,
)

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/<int:pk>/", NotificationDetailView.as_view(), name="notification-detail"),
    path("notifications/<int:pk>/read/", MarkNotificationReadView.as_view(), name="notification-read"),
    path("notifications/read-all/", MarkAllNotificationsReadView.as_view(), name="notification-read-all"),
    path("notifications/unread-count/", UnreadNotificationCountView.as_view(), name="notification-unread-count"),
    path("notifications/email-logs/", EmailLogListView.as_view(), name="notification-email-logs"),
]
