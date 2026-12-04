# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- Logistics team: uploads scanned transporter bills (with Laser's freight order or work order) and checks each bill matches its freight order.
- Accounts team: reviews the flagged bills before passing them for payment.

## Product Purpose
Internal tool of Laser Power & Infra Ltd. Reads a scanned transporter bill PDF (OCR plus rules; an AI layer is planned for bills the OCR cannot read), shows every field read next to the scan, and says whether the bill agrees with the freight order: FO number, rate, totals. Success = a reviewer trusts a green bill without re-reading it, and finds what is wrong on a flagged bill in seconds.

## Operating Context
- Office LAN, desktop browsers, no login. Served by a FastAPI app (`app.py`), one static page `static/index.html`, no build step.
- Usually a few bills at a time; month-end batches of 10-50.
- One bill is parsed at a time on the server, about 15-20 s each; uploads queue.
- Planned: RabbitMQ queue for uploads, a database for history.

## Capabilities and Constraints
- `POST /api/parse?name=<file>` with the raw PDF body returns JSON: `bill`, `freight_order`, `match` (`fo_no_match`, `rate_match`, `totals_add_up`, `bill_freight`, `fo_rates`), `problems` (empty list = correct), or `error`.
- The page keeps no history today; results live only in the open tab (the server keeps copies in `uploads/`).
- Names, dates, CN and lorry numbers are not cross-checked; the reviewer checks them on the scan.

## Brand Commitments
- Company: Laser Power & Infra Ltd. No logo, colours or fonts supplied; do not invent a logo.

## Product Principles
1. The verdict first: correct or not, and exactly why, before any detail.
2. The scan is the source of truth; every read value must be easy to compare against it.
3. Batches must stay scannable: one row per bill, drill into one.
4. Never imply a check passed when it was not run.
