from django.db import models


class TimeStampedModel(models.Model):
    """
    Abstract base model that adds created_at and updated_at.

    Abstract means Django creates no table for it; each model that
    inherits it gets the two columns in its own table.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
