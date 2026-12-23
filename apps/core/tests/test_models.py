from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.core.models import TimeStampedModel

from .test_models_support import SampleTimestampedItem


class TimeStampedModelTests(TestCase):
    def test_is_abstract(self):
        self.assertTrue(TimeStampedModel._meta.abstract)

    def test_timestamps_set_on_create(self):
        before = timezone.now()
        item = SampleTimestampedItem.objects.create(name="first")
        self.assertGreaterEqual(item.created_at, before)
        self.assertGreaterEqual(item.updated_at, before)

    def test_updated_at_changes_and_created_at_stays(self):
        item = SampleTimestampedItem.objects.create(name="first")
        old_created, old_updated = item.created_at, item.updated_at

        # Push the stored time back so the change is visible.
        SampleTimestampedItem.objects.filter(pk=item.pk).update(
            updated_at=old_updated - timedelta(minutes=5)
        )
        item.refresh_from_db()
        item.name = "renamed"
        item.save()
        item.refresh_from_db()

        self.assertEqual(item.created_at, old_created)
        self.assertGreater(item.updated_at, old_updated - timedelta(minutes=5))
