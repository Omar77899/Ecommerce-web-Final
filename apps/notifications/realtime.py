from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import Q

from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationSerializer


def push_notification_update(user, notification=None):
    """Push a new notification and the current unread count to one user."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    unread_count = Notification.objects.filter(user=user, is_read=False).count()
    payload = {"type": "unread_count", "unread_count": unread_count}
    if notification is not None:
        payload["notification"] = NotificationSerializer(notification).data

    async_to_sync(channel_layer.group_send)(
        f"notifications_{user.pk}",
        {"type": "notification.update", "payload": payload},
    )


def push_unread_count(user):
    push_notification_update(user)
