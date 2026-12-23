from rest_framework import serializers

from apps.notifications.models import Notification, EmailLog


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "order",
            "event",
            "title",
            "message",
            "is_read",
            "created_at",
        ]
        read_only_fields = fields


class EmailLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailLog
        fields = [
            "id",
            "order",
            "email",
            "subject",
            "status",
            "error_message",
            "sent_at",
            "created_at",
        ]
        read_only_fields = fields
