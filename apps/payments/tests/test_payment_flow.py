from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Address
from apps.cart.models import Cart, CartItem
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import expire_reservations
from apps.payments.models import Payment
from apps.products.models import Category, Product, ProductVariant, StockHistory

User = get_user_model()

PLACE = "/api/v1/orders/place/"


class CommitClient(APIClient):
    """Runs on_commit callbacks (notifications) like a real request would.

    Django's TestCase never commits, so without this they would never fire.
    """

    def __init__(self, testcase, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._testcase = testcase

    def request(self, **kwargs):
        with self._testcase.captureOnCommitCallbacks(execute=True):
            return super().request(**kwargs)


def unwrap(response):
    """Success bodies are {success, message, data}; plain bodies pass through."""
    body = response.json()
    return body.get("data", body) if isinstance(body, dict) else body


@override_settings(
    NOTIFICATION_EMAIL_ASYNC=False,
    BKASH_NUMBER="01711111111",
    BKASH_MAX_ATTEMPTS=3,
    COD_MAX_ACTIVE_ORDERS=2,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class PaymentFlowBase(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="c@example.com", password="x", is_verified=True
        )
        self.staff = User.objects.create_user(
            email="admin@example.com", password="x", is_staff=True, is_verified=True
        )
        category = Category.objects.create(name="Phones", slug="phones")
        self.product = Product.objects.create(
            category=category, name="Phone", slug="phone", sku="P1", price=Decimal("1000.00")
        )
        self.variant = ProductVariant.objects.create(
            product=self.product, sku="P1-A", stock=10, is_default=True
        )
        self.address = Address.objects.create(
            user=self.customer, full_name="Rahim", phone="01799999999",
            address_line="House 1, Road 2", city="Dhaka", postal_code="1205",
        )
        cache.clear()  # reset throttle counters between tests
        self.client = CommitClient(self)
        self.client.force_authenticate(self.customer)
        self.admin_client = CommitClient(self)
        self.admin_client.force_authenticate(self.staff)

    # helpers --------------------------------------------------------------
    def fill_cart(self, qty=2, user=None):
        cart, _ = Cart.objects.get_or_create(user=user or self.customer)
        CartItem.objects.update_or_create(
            cart=cart, variant=self.variant, defaults={"quantity": qty}
        )

    def place(self, method, client=None, **extra):
        payload = {"payment_method": method, "address_id": self.address.pk}
        payload.update(extra)
        return (client or self.client).post(PLACE, payload, format="json")

    def place_bkash(self, qty=2):
        self.fill_cart(qty)
        response = self.place("bkash")
        self.assertEqual(response.status_code, 201, response.content)
        return Order.objects.get(pk=unwrap(response)["id"])

    def submit(self, order, trx="9A1B2C3D4E", sender="01712345678"):
        return self.client.post(
            f"/api/v1/orders/{order.pk}/payment/bkash/",
            {"trx_id": trx, "sender_number": sender}, format="json",
        )

    def stock(self):
        self.variant.refresh_from_db()
        return self.variant.stock


class PlaceOrderTests(PaymentFlowBase):
    def test_bkash_order_is_pending_and_reserved_without_taking_stock(self):
        order = self.place_bkash(qty=2)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.payment_method, "bkash")
        self.assertEqual(order.total_amount, Decimal("2000.00"))
        self.assertIsNotNone(order.reservation_expires_at)
        self.assertEqual(order.payment.status, Payment.Status.AWAITING_TRX)
        self.assertEqual(self.stock(), 10)  # taken only after admin approval
        self.assertEqual(CartItem.objects.count(), 0)

    def test_cod_order_is_confirmed_and_takes_stock_immediately(self):
        self.fill_cart(3)
        response = self.place("cod")
        self.assertEqual(response.status_code, 201, response.content)
        order = Order.objects.get(pk=unwrap(response)["id"])
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.UNPAID)
        self.assertEqual(order.payment.status, Payment.Status.COD_PENDING)
        self.assertEqual(self.stock(), 7)
        self.assertTrue(
            StockHistory.objects.filter(variant=self.variant, quantity=3).exists()
        )

    def test_address_is_copied_to_order(self):
        order = self.place_bkash()
        self.address.city = "Chattogram"
        self.address.save()
        order.refresh_from_db()
        self.assertEqual(order.shipping_city, "Dhaka")
        self.assertEqual(order.shipping_phone, "01799999999")

    def test_payment_method_and_address_are_required(self):
        self.fill_cart()
        self.assertEqual(self.client.post(PLACE, {}, format="json").status_code, 400)
        self.assertEqual(self.place("paypal").status_code, 400)
        self.assertEqual(self.place("cod", address_id=99999).status_code, 400)

    def test_cannot_use_someone_elses_address(self):
        other = User.objects.create_user(email="o@example.com", password="x")
        foreign = Address.objects.create(
            user=other, full_name="X", phone="01700000000", address_line="a", city="b"
        )
        self.fill_cart()
        self.assertEqual(self.place("cod", address_id=foreign.pk).status_code, 400)

    def test_empty_cart_keeps_old_error_shape(self):
        Cart.objects.create(user=self.customer)
        response = self.place("cod")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Your cart is empty.", str(response.json()))

    def test_not_enough_stock_blocks_order(self):
        self.fill_cart(11)
        response = self.place("bkash")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_reserved_stock_counts_against_the_next_buyer(self):
        self.place_bkash(qty=8)
        other = User.objects.create_user(email="o@example.com", password="x", is_verified=True)
        other_client = CommitClient(self)
        other_client.force_authenticate(other)
        Address.objects.create(user=other, full_name="O", phone="01700000000", address_line="a", city="b")
        self.fill_cart(5, user=other)
        address = other.addresses.first()
        response = other_client.post(
            PLACE, {"payment_method": "cod", "address_id": address.pk}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_cod_requires_verified_account(self):
        self.customer.is_verified = False
        self.customer.save()
        self.fill_cart()
        self.assertEqual(self.place("cod").status_code, 400)

    def test_cod_open_order_limit(self):
        for _ in range(2):
            self.fill_cart(1)
            self.assertEqual(self.place("cod").status_code, 201)
        self.fill_cart(1)
        self.assertEqual(self.place("cod").status_code, 400)

    def test_bkash_disabled_when_no_number(self):
        self.fill_cart()
        with override_settings(BKASH_NUMBER=""):
            self.assertEqual(self.place("bkash").status_code, 400)

    def test_response_includes_payment_block(self):
        self.fill_cart()
        data = unwrap(self.place("bkash"))
        self.assertEqual(data["payment_method"], "bkash")
        self.assertEqual(data["payment"]["status"], "awaiting_trx")
        self.assertTrue(data["payment"]["can_submit_trx"])


class BkashSubmitTests(PaymentFlowBase):
    def test_submit_moves_payment_to_submitted_and_alerts_staff(self):
        order = self.place_bkash()
        response = self.submit(order)
        self.assertEqual(response.status_code, 200, response.content)
        order.refresh_from_db()
        payment = order.payment
        self.assertEqual(payment.status, Payment.Status.SUBMITTED)
        self.assertEqual(payment.trx_id, "9A1B2C3D4E")
        self.assertEqual(payment.attempts, 1)
        # stock stays held for the admin review window
        self.assertGreater(order.reservation_expires_at, timezone.now() + timedelta(hours=23))
        self.assertTrue(
            Notification.objects.filter(
                user=self.staff, event=Notification.Event.PAYMENT_SUBMITTED
            ).exists()
        )

    def test_trx_id_is_normalised_and_validated(self):
        order = self.place_bkash()
        self.assertEqual(self.submit(order, trx="12").status_code, 400)
        self.assertEqual(self.submit(order, sender="12345").status_code, 400)
        self.assertEqual(self.submit(order, trx="9a1b 2c3d4e", sender="+8801712345678").status_code, 200)
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.trx_id, "9A1B2C3D4E")
        self.assertEqual(order.payment.sender_number, "01712345678")

    def test_same_trx_id_cannot_be_used_on_two_orders(self):
        first = self.place_bkash()
        self.assertEqual(self.submit(first).status_code, 200)
        second = self.place_bkash()
        response = self.submit(second)
        self.assertEqual(response.status_code, 400)
        self.assertIn("already been used", str(response.json()))

    def test_cannot_submit_twice_while_waiting(self):
        order = self.place_bkash()
        self.submit(order)
        self.assertEqual(self.submit(order, trx="ZZZZZZZZZZ").status_code, 400)

    def test_other_customer_cannot_submit_for_my_order(self):
        order = self.place_bkash()
        other = User.objects.create_user(email="o@example.com", password="x")
        other_client = CommitClient(self)
        other_client.force_authenticate(other)
        response = other_client.post(
            f"/api/v1/orders/{order.pk}/payment/bkash/",
            {"trx_id": "9A1B2C3D4E", "sender_number": "01712345678"}, format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_submit_after_window_expired(self):
        order = self.place_bkash()
        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(self.submit(order).status_code, 400)

    def test_cod_order_has_no_trx_submit(self):
        self.fill_cart()
        order = Order.objects.get(pk=unwrap(self.place("cod"))["id"])
        self.assertEqual(self.submit(order).status_code, 400)


class AdminApprovalTests(PaymentFlowBase):
    def approve(self, payment, **body):
        return self.admin_client.post(
            f"/api/v1/admin/payments/{payment.pk}/approve/", body, format="json"
        )

    def reject(self, payment, **body):
        return self.admin_client.post(
            f"/api/v1/admin/payments/{payment.pk}/reject/", body, format="json"
        )

    def submitted(self, qty=2, trx="9A1B2C3D4E"):
        order = self.place_bkash(qty)
        self.assertEqual(self.submit(order, trx=trx).status_code, 200)
        order.refresh_from_db()
        return order

    def test_approve_confirms_order_takes_stock_and_notifies(self):
        order = self.submitted(qty=2)
        response = self.approve(order.payment, amount_received="2000.00", note="ok")
        self.assertEqual(response.status_code, 200, response.content)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order.payment.status, Payment.Status.VERIFIED)
        self.assertEqual(order.payment.verified_by, self.staff)
        self.assertEqual(self.stock(), 8)
        self.assertTrue(
            Notification.objects.filter(
                user=self.customer, event=Notification.Event.PAYMENT_APPROVED
            ).exists()
        )
        self.assertEqual(order.payment.events.filter(action="approved").count(), 1)

    def test_double_approve_does_not_take_stock_twice(self):
        order = self.submitted(qty=2)
        self.assertEqual(self.approve(order.payment).status_code, 200)
        self.assertEqual(self.approve(order.payment).status_code, 400)
        self.assertEqual(self.stock(), 8)

    def test_underpaid_amount_cannot_be_approved(self):
        order = self.submitted(qty=2)
        response = self.approve(order.payment, amount_received="500.00")
        self.assertEqual(response.status_code, 400)
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, Payment.Status.SUBMITTED)

    def test_customer_cannot_approve(self):
        order = self.submitted()
        response = self.client.post(f"/api/v1/admin/payments/{order.payment.pk}/approve/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get("/api/v1/admin/payments/").status_code, 403)

    def test_cannot_approve_when_reservation_expired(self):
        order = self.submitted()
        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(self.approve(order.payment).status_code, 400)
        self.assertEqual(self.stock(), 10)

    def test_reject_lets_customer_retry_with_new_trx(self):
        order = self.submitted()
        self.assertEqual(self.reject(order.payment, note="Not found").status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.payment.status, Payment.Status.REJECTED)
        self.assertTrue(
            Notification.objects.filter(
                user=self.customer, event=Notification.Event.PAYMENT_REJECTED,
                message__contains="Not found",
            ).exists()
        )
        self.assertEqual(self.submit(order, trx="NEWTRX12345"[:10]).status_code, 200)
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.attempts, 2)

    def test_rejected_trx_id_can_be_reused_by_someone_else_only_after_rejection(self):
        order = self.submitted(trx="SAMETRX001")
        self.reject(order.payment)
        other = self.place_bkash()
        self.assertEqual(self.submit(other, trx="SAMETRX001").status_code, 200)

    def test_third_rejection_cancels_order_and_releases_stock(self):
        order = self.place_bkash(qty=2)
        for i in range(3):
            self.assertEqual(self.submit(order, trx=f"TRXNUMBER{i}").status_code, 200)
            order.payment.refresh_from_db()
            self.assertEqual(self.reject(order.payment).status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.FAILED)
        self.assertEqual(order.reservation_status, Order.ReservationStatus.RELEASED)
        self.assertEqual(self.submit(order, trx="TRXNUMBER9").status_code, 400)

    def test_admin_list_filter_and_search(self):
        order = self.submitted(trx="FINDME0001")
        self.fill_cart()
        self.place("cod")
        response = self.admin_client.get("/api/v1/admin/payments/?status=submitted")
        results = unwrap(response)["results"]
        self.assertEqual([r["trx_id"] for r in results], ["FINDME0001"])
        self.assertEqual(results[0]["customer_email"], "c@example.com")
        response = self.admin_client.get("/api/v1/admin/payments/?search=FINDME")
        self.assertEqual(len(unwrap(response)["results"]), 1)
        detail = self.admin_client.get(f"/api/v1/admin/payments/{order.payment.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(unwrap(detail)["events"][0]["action"], "created")


class CodTests(PaymentFlowBase):
    def cod_order(self, qty=2):
        self.fill_cart(qty)
        return Order.objects.get(pk=unwrap(self.place("cod"))["id"])

    def set_status(self, order, status):
        return self.admin_client.patch(
            f"/api/v1/admin/orders/{order.pk}/status/", {"status": status}, format="json"
        )

    def test_cod_can_be_fulfilled_then_cash_collected(self):
        order = self.cod_order()
        # cash cannot be collected before shipping
        early = self.admin_client.post(f"/api/v1/admin/orders/{order.pk}/cod-collected/")
        self.assertEqual(early.status_code, 400)
        for status in ("processing", "shipped"):
            self.assertEqual(self.set_status(order, status).status_code, 200)
        done = self.admin_client.post(f"/api/v1/admin/orders/{order.pk}/cod-collected/")
        self.assertEqual(done.status_code, 200, done.content)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order.payment.status, Payment.Status.COD_COLLECTED)
        # idempotent
        again = self.admin_client.post(f"/api/v1/admin/orders/{order.pk}/cod-collected/")
        self.assertEqual(again.status_code, 200)

    def test_unpaid_bkash_order_still_cannot_be_fulfilled(self):
        self.fill_cart()
        order = Order.objects.get(pk=unwrap(self.place("bkash"))["id"])
        self.assertEqual(self.set_status(order, "processing").status_code, 400)

    def test_customer_cancel_cod_restores_stock(self):
        order = self.cod_order(qty=3)
        self.assertEqual(self.stock(), 7)
        response = self.client.post(f"/api/v1/orders/{order.pk}/cancel/")
        self.assertEqual(response.status_code, 200, response.content)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.payment.status, Payment.Status.CANCELLED)
        self.assertEqual(self.stock(), 10)

    def test_customer_cannot_cancel_cod_after_processing(self):
        order = self.cod_order()
        self.set_status(order, "processing")
        response = self.client.post(f"/api/v1/orders/{order.pk}/cancel/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.stock(), 8)


class CancelAndExpiryTests(PaymentFlowBase):
    def test_cancel_unpaid_bkash_releases_reservation(self):
        order = self.place_bkash(qty=8)
        response = self.client.post(f"/api/v1/orders/{order.pk}/cancel/")
        self.assertEqual(response.status_code, 200, response.content)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.reservation_status, Order.ReservationStatus.RELEASED)
        self.assertEqual(order.payment.status, Payment.Status.CANCELLED)
        self.fill_cart(10)
        self.assertEqual(self.place("cod").status_code, 201)

    def test_cannot_cancel_while_payment_is_being_verified(self):
        order = self.place_bkash()
        self.submit(order)
        response = self.client.post(f"/api/v1/orders/{order.pk}/cancel/")
        self.assertEqual(response.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_expiry_command_cancels_payment_too(self):
        order = self.place_bkash()
        Order.objects.filter(pk=order.pk).update(
            reservation_expires_at=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(expire_reservations(), 1)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.EXPIRED)
        self.assertEqual(order.payment.status, Payment.Status.CANCELLED)

    def test_old_orders_without_payment_still_serialize(self):
        old = Order.objects.create(user=self.customer, total_amount=Decimal("10.00"))
        response = self.client.get(f"/api/v1/orders/{old.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(unwrap(response)["payment"])
        self.assertEqual(unwrap(response)["payment_method"], "")

    def test_payment_config_is_public(self):
        response = APIClient().get("/api/v1/payments/config/")
        self.assertEqual(response.status_code, 200)
        data = unwrap(response)
        self.assertEqual(data["bkash"]["number"], "01711111111")
        self.assertTrue(data["cod"]["enabled"])


class EmailIsOffTheRequestPathTests(PaymentFlowBase):
    @override_settings(NOTIFICATION_EMAIL_ASYNC=True)
    def test_place_order_does_not_send_email_inside_the_request(self):
        self.fill_cart()
        with mock.patch("apps.notifications.services._email_executor") as executor:
            response = self.place("bkash")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(executor.submit.called)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_still_sent_when_async_is_off(self):
        self.fill_cart()
        self.place("bkash")
        self.assertEqual(len(mail.outbox), 1)

    def test_notification_failure_never_breaks_order(self):
        self.fill_cart()
        with mock.patch(
            "apps.notifications.services.create_order_notification",
            side_effect=RuntimeError("boom"),
        ):
            response = self.place("bkash")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
