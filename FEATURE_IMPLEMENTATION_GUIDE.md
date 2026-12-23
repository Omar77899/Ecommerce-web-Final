# E-commerce Backend – Feature Expansion

This update keeps the existing app names, existing URL patterns, authentication and payment workflow. New functionality is added in `apps.commerce` and `apps.reports`; the existing `orders`, `products`, and `payments` apps receive backward-compatible extensions.

## Important migration step

The editing environment did not have Django/dependencies installed and could not access the package index, so migrations could not be generated or executed here. On your project machine, activate the same virtual environment used by the project and run:

```bash
python manage.py makemigrations commerce orders
python manage.py makemigrations reports
python manage.py migrate
python manage.py check
```

Do not delete or replace your existing migration files. Back up your database before migrating.

## Existing workflows retained

- Existing registration, login, JWT, OTP, profile and address APIs
- Existing category, product, variant and image APIs
- Existing cart APIs
- Existing order placement, listing, detail and cancellation URLs
- Existing bKash TrxID approval/rejection and COD payment endpoints
- Existing stock adjustment URL
- Existing notification endpoints

Checkout request additions are optional, so old requests remain valid:

```json
{
  "payment_method": "cod",
  "address_id": 1,
  "coupon_code": "WELCOME10",
  "shipping_method_id": 1
}
```

If coupon or shipping method is omitted, discount and shipping charge are zero. `total_amount` is now the payable total; `subtotal_amount`, `discount_amount`, and `shipping_charge` are returned separately.

## New API endpoints (all under `/api/v1/`)

### Wishlist
- `GET /wishlist/` – current user's wishlist
- `POST /wishlist/` – body: `{"product": 1}`
- `DELETE /wishlist/{id}/` – remove own item

### Reviews and ratings
- `GET /products/{product_id}/reviews/` – approved reviews
- `POST /products/{product_id}/reviews/` – body: `{"rating": 5, "title": "Great", "comment": "..."}`
- `GET /admin/reviews/` – admin moderation queue/list
- `PATCH /admin/reviews/{id}/moderate/` – body: `{"is_approved": true}`

A review is allowed only for a product in a delivered order owned by the customer. One review per user/product. New reviews are hidden until approved.

### Coupons and shipping
- `POST /coupons/validate/` – body: `{"code": "WELCOME10", "order_amount": "2000.00"}`
- `GET /shipping-methods/` – active shipping options
- `GET|POST /admin/coupons/`
- `GET|PATCH|PUT|DELETE /admin/coupons/{id}/`
- `GET|POST /admin/shipping-methods/`
- `GET|PUT|PATCH|DELETE /admin/shipping-methods/{id}/`

Coupon validation at checkout is repeated inside the atomic order service; do not rely on the preview endpoint as the final validation. Coupon usage count increments when an order is created. Configure your cancellation/refund coupon policy before production.

### Returns and refunds
- `GET|POST /returns/` – customer's requests
- `GET /admin/returns/` – admin queue
- `PATCH /admin/returns/{id}/` – admin updates status, note and refund amount

Only paid, delivered orders can be submitted. This is a manual return/refund workflow; it does not send money back through bKash or any payment gateway. Admin must verify the return and process the actual refund separately.

### Tracking and status history
- `GET /orders/{order_id}/tracking/` – customer-visible tracking events
- `GET /orders/{order_id}/status-history/` – status changes
- `POST /admin/orders/{order_id}/tracking/` – body: `{"status":"in_transit", "location":"Dhaka Hub", "description":"Parcel reached hub", "is_customer_visible":true}`

Admin order status changes are recorded in both status history and tracking. Manual tracking events can be added by admins.

### Low stock
- `GET /admin/inventory/low-stock/` – alerts for active thresholds
- `GET|POST /admin/inventory/low-stock-settings/` – configure a variant threshold
- `GET|PATCH|PUT|DELETE /admin/inventory/low-stock-settings/{id}/`
- `GET /admin/stock/history/` – stock movement audit history; optional `?variant=ID`
- Existing `POST /stock/adjust/` remains the stock adjustment endpoint.

Variants without a custom threshold use a default alert threshold of 5 units in the alert endpoint.

### Reports
- `GET /admin/reports/sales/` – paid sales summary; optional `?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`
- `GET /admin/reports/sales/monthly/` – paid monthly totals
- `GET /admin/reports/products/best-selling/` – paid units and revenue by product/SKU
- `GET /admin/reports/inventory/` – inventory overview

## Production notes

1. Configure PostgreSQL and Redis before production. The existing SQLite and InMemory Channels settings are development-oriented.
2. Configure a real refund process and return policy; the API currently records admin decisions only.
3. Add scheduled monitoring for low-stock alerts (the endpoint provides the alert list; it does not send email/SMS automatically).
4. Add a scheduled command or task for reservation expiry using the existing `expire_stock_reservations` management command.
5. Run tests and Postman acceptance tests after migrations. This archive was syntax-checked only; database migrations and integration tests were not executed in this environment.
