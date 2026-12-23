"""Payment workflow: manual bKash (customer TrxID + admin check) and COD.

Every function that changes money state runs in one transaction and locks
the payment row first, so two admins (or a double click) cannot approve or
reject the same payment twice.
"""
import re
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.notifications.models import Notification
from apps.notifications.services import notify_after_commit
from apps.orders.models import Order
from apps.orders.services import (
    confirm_cod_order,
    confirm_paid_order,
    mark_payment_failed,
)
from apps.payments.models import Payment, PaymentEvent

_PHONE_RE = re.compile(r"^01[3-9]\d{8}$")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def normalize_bd_phone(value):
    """'+880 1712-345678' / '8801712345678' -> '01712345678'. Returns None if invalid."""
    digits = re.sub(r"[\s\-]", "", str(value or ""))
    if digits.startswith("+880"):
        digits = "0" + digits[4:]
    elif digits.startswith("880"):
        digits = "0" + digits[3:]
    return digits if _PHONE_RE.match(digits) else None


def normalize_trx_id(value):
    return re.sub(r"\s", "", str(value or "")).upper()


def _log(payment, action, actor=None, note=""):
    PaymentEvent.objects.create(
        payment=payment, action=action, actor=actor,
        trx_id=payment.trx_id, note=note[:255],
    )


def _locked_payment(payment_id):
    try:
        return Payment.objects.select_for_update(of=("self",)).select_related("order").get(pk=payment_id)
    except Payment.DoesNotExist:
        raise ValidationError("Payment not found.")


# ---------------------------------------------------------------------------
# Creation (called from place_order)
# ---------------------------------------------------------------------------
def create_payment(order, method):
    if method == Order.PaymentMethod.BKASH:
        status = Payment.Status.AWAITING_TRX
    else:
        status = Payment.Status.COD_PENDING
    payment = Payment.objects.create(
        order=order, method=method, status=status, amount=order.total_amount
    )
    _log(payment, PaymentEvent.Action.CREATED, actor=order.user)
    return payment


# ---------------------------------------------------------------------------
# Customer: submit the bKash TrxID
# ---------------------------------------------------------------------------
@transaction.atomic
def submit_bkash_trx(*, order_id, user, trx_id, sender_number):
    try:
        order = Order.objects.select_for_update().get(pk=order_id, user=user)
    except Order.DoesNotExist:
        raise ValidationError("Order not found.")
    payment = _locked_payment(order.payment.pk) if hasattr(order, "payment") else None

    if payment is None or payment.method != Payment.Method.BKASH:
        raise ValidationError("This order is not a bKash order.")
    if payment.status in (Payment.Status.SUBMITTED, Payment.Status.VERIFIED):
        raise ValidationError("A payment for this order is already submitted.")
    if payment.status not in (Payment.Status.AWAITING_TRX, Payment.Status.REJECTED):
        raise ValidationError("This order can no longer accept a payment.")

    now = timezone.now()
    if (
        order.status != Order.Status.PENDING
        or order.reservation_status != Order.ReservationStatus.RESERVED
        or not order.reservation_expires_at
        or order.reservation_expires_at <= now
    ):
        raise ValidationError("The payment time for this order has expired. Please place a new order.")
    if payment.attempts >= settings.BKASH_MAX_ATTEMPTS:
        raise ValidationError("You have used all payment attempts for this order.")

    if Payment.objects.filter(
        trx_id=trx_id,
        status__in=[Payment.Status.SUBMITTED, Payment.Status.VERIFIED],
    ).exclude(pk=payment.pk).exists():
        raise ValidationError({"trx_id": ["This TrxID has already been used."]})

    payment.trx_id = trx_id
    payment.sender_number = sender_number
    payment.attempts += 1
    payment.status = Payment.Status.SUBMITTED
    payment.submitted_at = now
    payment.admin_note = ""
    try:
        with transaction.atomic():
            payment.save()
    except IntegrityError:
        raise ValidationError({"trx_id": ["This TrxID has already been used."]})

    # Keep the stock held while an admin checks the payment.
    order.reservation_expires_at = now + timedelta(hours=settings.BKASH_REVIEW_HOURS)
    order.save(update_fields=["reservation_expires_at", "updated_at"])

    _log(payment, PaymentEvent.Action.SUBMITTED, actor=user)
    notify_after_commit(order, Notification.Event.PAYMENT_SUBMITTED)
    return order


# ---------------------------------------------------------------------------
# Admin: approve / reject
# ---------------------------------------------------------------------------
@transaction.atomic
def approve_payment(*, payment_id, admin, amount_received=None, note=""):
    payment = _locked_payment(payment_id)
    if payment.method != Payment.Method.BKASH:
        raise ValidationError("Only bKash payments are approved here.")
    if payment.status != Payment.Status.SUBMITTED:
        raise ValidationError("Only a submitted payment can be approved.")
    if amount_received is not None and amount_received < payment.amount:
        raise ValidationError({
            "amount_received": [
                f"Received amount is less than the order total ({payment.amount}). "
                "Reject the payment or ask the customer to pay the difference."
            ]
        })

    order = confirm_paid_order(payment.order_id)  # stock + order status

    payment.status = Payment.Status.VERIFIED
    payment.amount_received = amount_received
    payment.verified_by = admin
    payment.verified_at = timezone.now()
    payment.admin_note = note[:255]
    payment.save()

    _log(payment, PaymentEvent.Action.APPROVED, actor=admin, note=note)
    notify_after_commit(order, Notification.Event.PAYMENT_APPROVED)
    return payment


@transaction.atomic
def reject_payment(*, payment_id, admin, note=""):
    payment = _locked_payment(payment_id)
    if payment.method != Payment.Method.BKASH:
        raise ValidationError("Only bKash payments are rejected here.")
    if payment.status != Payment.Status.SUBMITTED:
        raise ValidationError("Only a submitted payment can be rejected.")

    order = payment.order
    reason = note.strip() or "The TrxID could not be matched with a payment."
    out_of_attempts = payment.attempts >= settings.BKASH_MAX_ATTEMPTS

    payment.status = Payment.Status.REJECTED
    payment.verified_by = admin
    payment.verified_at = timezone.now()
    payment.admin_note = reason[:255]
    payment.save()
    _log(payment, PaymentEvent.Action.REJECTED, actor=admin, note=reason)

    if out_of_attempts:
        # No attempts left: close the order and give the stock back.
        mark_payment_failed(order.pk)
        message = (
            f"Your payment for order #{order.pk} was rejected: {reason} "
            "No attempts are left, so the order has been cancelled."
        )
    else:
        # Let the customer try again with a fresh payment window.
        order.reservation_expires_at = timezone.now() + timedelta(
            minutes=settings.BKASH_PAYMENT_WINDOW_MINUTES
        )
        order.save(update_fields=["reservation_expires_at", "updated_at"])
        left = settings.BKASH_MAX_ATTEMPTS - payment.attempts
        message = (
            f"Your payment for order #{order.pk} was rejected: {reason} "
            f"Please submit the correct TrxID ({left} attempt(s) left)."
        )
    order.refresh_from_db()
    notify_after_commit(order, Notification.Event.PAYMENT_REJECTED, message=message)
    return payment


# ---------------------------------------------------------------------------
# Admin: Cash on Delivery collected
# ---------------------------------------------------------------------------
@transaction.atomic
def mark_cod_collected(*, order_id, admin):
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise ValidationError("Order not found.")
    payment = _locked_payment(order.payment.pk) if hasattr(order, "payment") else None

    if payment is None or payment.method != Payment.Method.COD:
        raise ValidationError("This is not a Cash on Delivery order.")
    if payment.status == Payment.Status.COD_COLLECTED:
        return payment
    if payment.status != Payment.Status.COD_PENDING or order.status not in (
        Order.Status.SHIPPED, Order.Status.DELIVERED,
    ):
        raise ValidationError("Cash can be collected only after the order is shipped.")

    payment.status = Payment.Status.COD_COLLECTED
    payment.amount_received = payment.amount
    payment.verified_by = admin
    payment.verified_at = timezone.now()
    payment.save()
    order.payment_status = Order.PaymentStatus.PAID
    order.save(update_fields=["payment_status", "updated_at"])
    _log(payment, PaymentEvent.Action.COLLECTED, actor=admin)
    return payment


# ---------------------------------------------------------------------------
# Cancellation (customer cancel / expiry)
# ---------------------------------------------------------------------------
def cancel_payment(payment):
    if payment.status in (Payment.Status.VERIFIED, Payment.Status.COD_COLLECTED):
        return payment
    payment.status = Payment.Status.CANCELLED
    payment.save(update_fields=["status", "updated_at"])
    _log(payment, PaymentEvent.Action.CANCELLED, actor=payment.order.user)
    return payment
