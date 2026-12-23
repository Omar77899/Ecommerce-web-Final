from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Shared building blocks. Depends on no other project app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
