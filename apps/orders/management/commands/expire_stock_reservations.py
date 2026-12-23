from django.core.management.base import BaseCommand
from apps.orders.services import expire_reservations


class Command(BaseCommand):
    help = "Expire unpaid stock reservations after their 15-minute window."

    def handle(self, *args, **options):
        count = expire_reservations()
        self.stdout.write(self.style.SUCCESS(f"Expired {count} reservation(s)."))
