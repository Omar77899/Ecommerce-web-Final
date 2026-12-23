from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Payment(TimeStampedModel):
    """One payment per order: manual bKash or Cash on Delivery."""

    class Method(models.TextChoices):
        BKASH = "bkash", "bKash"
        COD = "cod", "Cash on Delivery"

    class Status(models.TextChoices):
        # bKash
        AWAITING_TRX = "awaiting_trx", "Waiting for customer TrxID"
        SUBMITTED = "submitted", "Submitted - needs admin check"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        # Cash on Delivery
        COD_PENDING = "cod_pending", "Cash to be collected"
        COD_COLLECTED = "cod_collected", "Cash collected"
        # Shared
        CANCELLED = "cancelled", "Cancelled"

    order = models.OneToOneField(
        "orders.Order", on_delete=models.CASCADE, related_name="payment"
    )
    method = models.CharField(max_length=10, choices=Method.choices)
    status = models.CharField(max_length=15, choices=Status.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    # bKash details typed by the customer.
    trx_id = models.CharField(max_length=30, blank=True)
    sender_number = models.CharField(max_length=20, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    submitted_at = models.DateTimeField(null=True, blank=True)

    # Admin decision.
    amount_received = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_payments",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "method"])]
        constraints = [
            # The same TrxID can never back two live payments.
            models.UniqueConstraint(
                fields=["trx_id"],
                condition=models.Q(status__in=["submitted", "verified"]),
                name="unique_live_bkash_trx_id",
            )
        ]

    def __str__(self):
        return f"Payment #{self.pk} ({self.method}, {self.status})"


class PaymentEvent(TimeStampedModel):
    """Audit trail: who did what to a payment, and when."""

    class Action(models.TextChoices):
        CREATED = "created", "Created"
        SUBMITTED = "submitted", "TrxID submitted"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        COLLECTED = "collected", "Cash collected"
        CANCELLED = "cancelled", "Cancelled"

    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, related_name="events"
    )
    action = models.CharField(max_length=12, choices=Action.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_events",
    )
    trx_id = models.CharField(max_length=30, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.payment_id}: {self.action}"
