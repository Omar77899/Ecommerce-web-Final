from django.contrib import admin, messages
from rest_framework.exceptions import ValidationError

from apps.payments import services
from apps.payments.models import Payment, PaymentEvent


class PaymentEventInline(admin.TabularInline):
    model = PaymentEvent
    extra = 0
    can_delete = False
    readonly_fields = ["action", "actor", "trx_id", "note", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


def _error_text(exc):
    detail = exc.detail
    if isinstance(detail, dict):
        return "; ".join(f"{k}: {' '.join(map(str, v))}" for k, v in detail.items())
    if isinstance(detail, list):
        return " ".join(map(str, detail))
    return str(detail)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        "id", "order", "method", "status", "amount", "trx_id",
        "sender_number", "attempts", "submitted_at",
    ]
    list_filter = ["status", "method"]
    search_fields = ["trx_id", "sender_number", "order__user__email", "order__shipping_phone"]
    list_select_related = ["order"]
    actions = ["approve_selected", "reject_selected"]
    inlines = [PaymentEventInline]

    # Money fields are changed only through the actions / API, which keep
    # stock, order status and the audit trail in step.
    readonly_fields = [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Approve selected bKash payments")
    def approve_selected(self, request, queryset):
        done = 0
        for payment in queryset:
            try:
                services.approve_payment(payment_id=payment.pk, admin=request.user)
                done += 1
            except ValidationError as exc:
                self.message_user(
                    request, f"Payment #{payment.pk}: {_error_text(exc)}", messages.ERROR
                )
        if done:
            self.message_user(request, f"{done} payment(s) approved.", messages.SUCCESS)

    @admin.action(description="Reject selected bKash payments")
    def reject_selected(self, request, queryset):
        done = 0
        for payment in queryset:
            try:
                services.reject_payment(payment_id=payment.pk, admin=request.user)
                done += 1
            except ValidationError as exc:
                self.message_user(
                    request, f"Payment #{payment.pk}: {_error_text(exc)}", messages.ERROR
                )
        if done:
            self.message_user(request, f"{done} payment(s) rejected.", messages.SUCCESS)
