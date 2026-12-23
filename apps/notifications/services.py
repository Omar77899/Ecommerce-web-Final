import logging
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.mail import send_mail
from django.db import close_old_connections, transaction
from django.utils import timezone

from apps.notifications.models import EmailLog, Notification
from apps.notifications.realtime import push_notification_update

logger = logging.getLogger(__name__)

EVENT_CONTENT = {
    Notification.Event.ORDER_PLACED: ("Order placed successfully", "Your order #{order_id} has been placed successfully.", "Order received"),
    Notification.Event.ORDER_CONFIRMED: ("Order confirmed", "Your order #{order_id} has been confirmed.", "Order confirmed"),
    Notification.Event.ORDER_PROCESSING: ("Order is processing", "We have started processing your order #{order_id}.", "Order processing"),
    Notification.Event.ORDER_SHIPPED: ("Order shipped", "Your order #{order_id} has been shipped.", "Order shipped"),
    Notification.Event.ORDER_DELIVERED: ("Order delivered", "Your order #{order_id} has been delivered.", "Order delivered"),
    Notification.Event.ORDER_CANCELLED: ("Order cancelled", "Your order #{order_id} has been cancelled.", "Order cancelled"),
    Notification.Event.PAYMENT_SUBMITTED: ("Payment submitted", "We received your payment details for order #{order_id}. We will verify it shortly.", "Payment received for verification"),
    Notification.Event.PAYMENT_APPROVED: ("Payment verified", "Your payment for order #{order_id} is verified and the order is confirmed.", "Payment verified"),
    Notification.Event.PAYMENT_REJECTED: ("Payment rejected", "We could not verify your payment for order #{order_id}.", "Payment could not be verified"),
}

# Events that also alert every staff user.
STAFF_ALERT_EVENTS = (
    Notification.Event.ORDER_PLACED,
    Notification.Event.ORDER_CANCELLED,
    Notification.Event.PAYMENT_SUBMITTED,
)

# Staff see a different text for some events (the default text is written
# for the customer).
STAFF_MESSAGES = {
    Notification.Event.PAYMENT_SUBMITTED: "bKash payment needs verification for order #{order_id}.",
}

# One small pool: emails queue up here instead of blocking the request.
_email_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="notify-email")


def _create_user_notification(user, order, event, title, message):
    notification = Notification.objects.create(
        user=user, order=order, event=event, title=title, message=message
    )
    push_notification_update(user, notification)
    return notification


def _send_email_now(user_id, order_id, recipient, subject, message):
    email_log = EmailLog.objects.create(
        user_id=user_id, order_id=order_id, email=recipient, subject=subject,
        status=EmailLog.Status.FAILED,
    )
    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[recipient],
            fail_silently=False,
        )
        if sent_count == 1:
            email_log.status = EmailLog.Status.SENT
            email_log.sent_at = timezone.now()
        else:
            email_log.error_message = "Email backend did not confirm acceptance."
    except Exception as exc:
        email_log.error_message = str(exc)
        logger.exception("Notification email failed for order %s", order_id)
    email_log.save(update_fields=["status", "sent_at", "error_message", "updated_at"])


def _email_job(*args):
    # Background threads need their own DB connection housekeeping.
    close_old_connections()
    try:
        _send_email_now(*args)
    except Exception:
        logger.exception("Background notification email crashed")
    finally:
        close_old_connections()


def _send_notification_email(user, order, subject, message):
    recipient = user.email
    if not recipient:
        return
    args = (user.pk, order.pk if order else None, recipient, subject, message)
    if getattr(settings, "NOTIFICATION_EMAIL_ASYNC", True):
        _email_executor.submit(_email_job, *args)
    else:
        _send_email_now(*args)


def create_order_notification(order, event, message=None, email_subject=None):
    """Create customer notification; alert staff about events that need action.

    `message` / `email_subject` override the default text for this event.
    """
    title, message_template, default_subject = EVENT_CONTENT[event]
    message = message or message_template.format(order_id=order.pk)

    customer_notification = _create_user_notification(
        order.user, order, event, title, message
    )
    _send_notification_email(order.user, order, email_subject or default_subject, message)

    if event in STAFF_ALERT_EVENTS:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        staff_message = STAFF_MESSAGES.get(event, message)
        if event in STAFF_MESSAGES:
            staff_message = staff_message.format(order_id=order.pk)
        staff_users = User.objects.filter(is_staff=True, is_active=True).exclude(pk=order.user_id)
        username = order.user.get_username()
        for staff_user in staff_users.iterator():
            _create_user_notification(
                staff_user,
                order,
                event,
                f"{title} (Admin)",
                f"Order #{order.pk} by {username}: {staff_message}",
            )

    return customer_notification


def notify_after_commit(order, event, **kwargs):
    """Send a notification once the surrounding transaction commits.

    A failure here is logged and never breaks the API response: the order
    or payment change has already been saved.
    """
    def _run():
        try:
            create_order_notification(order, event, **kwargs)
        except Exception:
            logger.exception("Notification %s failed for order %s", event, order.pk)

    transaction.on_commit(_run)
