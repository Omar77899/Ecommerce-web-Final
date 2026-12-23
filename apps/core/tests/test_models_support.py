"""A concrete model used only by tests to exercise TimeStampedModel."""
from django.db import models

from apps.core.models import TimeStampedModel


class SampleTimestampedItem(TimeStampedModel):
    name = models.CharField(max_length=50)

    class Meta:
        app_label = "core"
