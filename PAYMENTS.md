# Payments: manual bKash + Cash on Delivery

## Setup
1. `pip install -r requirements.txt`
2. Add to `.env` (see `.env.example`): `BKASH_NUMBER`, `BKASH_ACCOUNT_TYPE`
3. `python manage.py migrate`
4. Run `python manage.py expire_stock_reservations` every few minutes (cron) so
   unpaid bKash orders expire and their stock is freed.

## Customer API
| Method | URL | Purpose |
|---|---|---|
| GET  | `/api/v1/payments/config/` | bKash number, type, instruction text, COD enabled |
| POST | `/api/v1/orders/place/` | body: `{"payment_method": "bkash" \| "cod", "address_id": 1}` |
| POST | `/api/v1/orders/<id>/payment/bkash/` | body: `{"trx_id": "...", "sender_number": "01XXXXXXXXX"}` |
| POST | `/api/v1/orders/<id>/cancel/` | cancel pending bKash / not-yet-processed COD order |

Order responses now include `payment_method`, `payment` (status, attempts_left,
can_submit_trx, ...) and the `shipping_*` address copy.

## Admin API
| Method | URL | Purpose |
|---|---|---|
| GET  | `/api/v1/admin/payments/?status=submitted` | payments waiting for a check (also `?method=`, `?search=`) |
| GET  | `/api/v1/admin/payments/<id>/` | detail + audit trail |
| POST | `/api/v1/admin/payments/<id>/approve/` | body (optional): `{"amount_received": "2000.00", "note": ""}` |
| POST | `/api/v1/admin/payments/<id>/reject/` | body (optional): `{"note": "TrxID not found"}` |
| POST | `/api/v1/admin/orders/<id>/cod-collected/` | cash received (order must be shipped/delivered) |

Django admin: **Payments** list has bulk "Approve" / "Reject" actions.

## Flows
- **bKash:** place order (pending, stock reserved 30 min) -> customer sends money and
  submits TrxID (stock held 24 h) -> admin approves (order confirmed, stock taken) or
  rejects (customer may retry; after 3 rejections the order is cancelled).
- **COD:** place order -> confirmed at once, stock taken -> admin processes/ships ->
  admin marks cash collected.

## Settings (all optional, defaults shown)
`BKASH_PAYMENT_WINDOW_MINUTES=30`, `BKASH_REVIEW_HOURS=24`, `BKASH_MAX_ATTEMPTS=3`,
`COD_MAX_ACTIVE_ORDERS=2`, `NOTIFICATION_EMAIL_ASYNC=True`.
