from django.contrib import admin

from apps.notifications.models import EmailLog, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "event", "title", "is_read", "created_at")
    list_filter = ("event", "is_read", "created_at")
    search_fields = ("user__email", "title", "message")
    readonly_fields = ("created_at", "updated_at")


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "subject", "status", "sent_at", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("email", "subject", "error_message")
    readonly_fields = (
        "user", "order", "email", "subject", "status",
        "error_message", "sent_at", "created_at", "updated_at",
    )
