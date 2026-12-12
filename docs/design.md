# Sanchara design

The full write-up, with diagrams, lives in Notion. This file is the version that ships with the code,
and it is the source of truth for endpoints, status codes, error codes and edge cases.

## Goal

A ticket booking system for movies, trains, buses and flights where a booking is never wrong: no oversold
seats, no double bookings on retry, no seats returned twice on cancel, and no money taken without either a
ticket or a refund. The database enforces each guarantee, and a test proves each one.

v1 (the Incubyte submission, tag `v1-submission` on `main`) covered events and bookings. v2 (branch `v2`)
adds four categories with routes, listings imported from outside sources, and Razorpay payments.

Out of scope: seat maps, seat classes (SL/3A, economy/business), multi-segment trips, waitlists, emails,
refresh tokens, caching layers, load testing, deployment, payment webhooks (reconciliation replaces them),
partial refunds.

## Stack

| Area | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI (sync endpoints), Pydantic v2 |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic (hand-written migrations) |
| Auth | JWT (HS256, 60 minutes), bcrypt |
| Frontend | Vite, React, TypeScript, Tailwind, TanStack Query, React Router |
| Tests | pytest on real Postgres; Vitest + React Testing Library |

## Code structure

```
backend/app/
  core/        config, db session, errors, security helpers
  health/      GET /api/health
  auth/        register, login, current user and admin guards
  events/      event CRUD, search, add-seats
  bookings/    book, my bookings, cancel, payment verify
  payments/    gateway protocol, Razorpay adapter, signatures, sweep (expire, reconcile, refund retry)
  imports/     catalog sources (TMDB, trains CSV, Duffel, bus sample) and the upsert service
```

Each feature has `router.py` (HTTP only), `service.py` (business rules), `repository.py` (SQL),
`schemas.py` (Pydantic) and `models.py` (SQLAlchemy). Services depend on repository Protocols.

## Data model

| Table | Columns | Guarantees |
| --- | --- | --- |
| users | id (uuid), name, email, password_hash, role (`user` / `admin`), created_at | email unique, stored lowercase |
| events | id (uuid), code, name, venue, category (`movie` / `train` / `bus` / `flight`), starts_at (timestamptz), ticket_price (numeric 10,2), seats_available (int), origin, destination, arrives_at, operator, source (`manual` default, `tmdb`, `trains_csv`, `duffel`, `bus_sample`), external_id, deleted_at, created_at, updated_at | code unique; `UNIQUE (source, external_id)` (manual rows have NULL external_id); `CHECK (seats_available >= 0)`; `CHECK (ticket_price = 0 OR ticket_price >= 1)`; category CHECK: train/bus/flight need origin, destination and `arrives_at > starts_at`, movies have none of them; indexes on starts_at and category |
| bookings | id (uuid), user_id → users, event_id → events, tickets (int), unit_price, total_price (numeric 10,2), status (`pending_payment` / `confirmed` / `cancelled` / `expired`), booked_at, cancelled_at, expires_at, provider_order_id, amount_paise (bigint), currency (`INR`), idempotency_key (nullable) | `CHECK (tickets BETWEEN 1 AND 10)`; `UNIQUE (user_id, idempotency_key)`; `UNIQUE (provider_order_id)`; partial unique (user_id, event_id) where status = `pending_payment`; index on (user_id, booked_at) |
| payments | id, booking_id → bookings, provider_payment_id, amount_paise, status (`captured`), created_at | `UNIQUE (provider_payment_id)` |
| refunds | id, booking_id → bookings, provider_payment_id, provider_refund_id, amount_paise, status (`pending` / `processed`), created_at, updated_at | `UNIQUE (provider_payment_id)`: one full refund per payment (someone who paid twice for one booking gets both back) |

All times are stored in UTC. Money is NUMERIC / `Decimal`, never float; amounts sent to Razorpay are whole
paise (`amount_paise`, BIGINT), fixed on the booking at booking time. For train, bus and flight, `venue` is
the departure station, stand or airport and `operator` is the train, bus operator or airline.

## Error format

Every error response has this shape. Unexpected errors return 500 with no stack trace.

```json
{
  "error": {
    "code": "NOT_ENOUGH_SEATS",
    "message": "Only 3 seats are left for this event.",
    "details": { "requested": 5, "available": 3 },
    "request_id": "7f3c2a9e-1b4d-4e8a-9c21-7d4e5f6a8b90"
  }
}
```

| Status | Code | When |
| --- | --- | --- |
| 401 | `UNAUTHENTICATED` | Missing, expired or invalid token |
| 401 | `INVALID_CREDENTIALS` | Wrong email or password (same message for both) |
| 403 | `FORBIDDEN` | Logged in but not allowed (not admin, not the booking owner) |
| 404 | `NOT_FOUND` | Unknown event or booking id |
| 409 | `EMAIL_TAKEN` | Register with an existing email |
| 409 | `EVENT_CODE_TAKEN` | Create or update with an existing event code |
| 409 | `NOT_ENOUGH_SEATS` | More tickets requested than seats left |
| 409 | `EVENT_STARTED` | Booking or cancelling once the event has started |
| 409 | `ALREADY_CANCELLED` | Cancelling a cancelled booking |
| 409 | `EVENT_HAS_BOOKINGS` | Deleting an event with pending or confirmed bookings |
| 409 | `PAYMENT_PENDING` | Booking an event where you already hold an unpaid booking (details carry its `booking_id`), or cancelling a booking that isn't paid yet |
| 409 | `BOOKING_EXPIRED` | Cancelling a booking that expired unpaid |
| 409 | `HOLD_EXPIRED` | Paying after the hold expired; the payment is refunded |
| 400 | `BAD_SIGNATURE` | Payment signature doesn't match the stored order |
| 503 | `PAYMENT_UNAVAILABLE` | Razorpay couldn't create the order; the hold is released |
| 409 | `PAYMENT_NOT_CAPTURED` | Verify called for a payment Razorpay hasn't captured (auto-capture must be on) |
| 422 | `VALIDATION_ERROR` | Input that doesn't make sense (bad types, ranges, past dates) |
| 500 | `INTERNAL_ERROR` | Anything unexpected |

## Endpoints

All endpoints except register, login and health need `Authorization: Bearer <token>`.
List endpoints take `limit` (default 20, max 100) and `offset` and return `{"items": [...], "total": n}`.

| Method and path | Who | Success | Errors |
| --- | --- | --- | --- |
| POST /api/auth/register | anyone | 201 user (no password hash) | 409 EMAIL_TAKEN, 422 |
| POST /api/auth/login | anyone | 200 `{"access_token", "token_type": "bearer"}` | 401 INVALID_CREDENTIALS |
| GET /api/events | user | 200 upcoming events, soonest first, each with `can_book` | 401 |
| GET /api/events/search | user | 200 filtered upcoming events | 422 |
| POST /api/events | admin | 201 event | 409 EVENT_CODE_TAKEN, 422, 403 |
| PUT /api/events/{id} | admin | 200 event | 404, 409 EVENT_CODE_TAKEN, 422, 403 |
| DELETE /api/events/{id} | admin | 204 | 404, 409 EVENT_HAS_BOOKINGS, 403 |
| POST /api/events/{id}/add-seats | admin | 200 event | 404, 422, 403 |
| POST /api/events/{id}/book | user | 201 booking (200 on an idempotent repeat), with `status`, `expires_at`, `amount_paise` and `payment`: `{"order_id", "key_id", "amount_paise", "currency"}` for a pending booking, null when no payment is needed | 404, 409 NOT_ENOUGH_SEATS, 409 EVENT_STARTED, 409 PAYMENT_PENDING, 422, 503 PAYMENT_UNAVAILABLE |
| POST /api/bookings/{id}/payment/verify | booking owner | 200 booking with status `confirmed` | 400 BAD_SIGNATURE, 403, 404, 409 HOLD_EXPIRED |
| GET /api/bookings/me | user | 200 own bookings, newest first, each with `can_cancel` and an event summary | 401 |
| POST /api/bookings/{id}/cancel | booking owner | 200 booking with status `cancelled` (a paid booking also gets a refund) | 403, 404, 409 ALREADY_CANCELLED, 409 EVENT_STARTED, 409 PAYMENT_PENDING, 409 BOOKING_EXPIRED |
| GET /api/health | anyone | 200 `{"status": "ok", "database": "ok"}` | 503 when the database is unreachable |

### Request bodies

- Register: `{"name", "email", "password"}`. Password at least 8 characters. Any `role` field is ignored.
- Login: `{"email", "password"}`.
- Create event: `{"code", "name", "venue", "category", "starts_at", "ticket_price", "seats_available"}`, plus
  `origin`, `destination`, `arrives_at` (required for train, bus, flight; rejected for movie) and optional `operator`.
- Verify payment: `{"razorpay_payment_id", "razorpay_signature"}`.
- Update event: any of `code, name, venue, category, starts_at, ticket_price`. A `seats_available` field is rejected with 422.
- Add seats: `{"seats": n}`, a whole number of at least 1.
- Book: `{"tickets": n}`, a whole number from 1 to 10 (`StrictInt`: `"2"` and `2.5` are rejected). Optional `Idempotency-Key` header.

### Search filters

`q` (name), `venue`, `category`, `origin`, `destination`, `date`, `from`, `to` (dates), `min_price`, `max_price`. All optional and combined with AND.
Name, venue, origin and destination are case-insensitive partial matches. `date` is one IST day. Ranges are inclusive. Dates are calendar days in IST
(`Asia/Kolkata`), converted to UTC. Only upcoming, non-deleted events. A reversed range or unknown category is 422.

## Business rules and decisions

| Case | Decision |
| --- | --- |
| Seat reservation | One statement: `UPDATE events SET seats_available = seats_available - :n WHERE id = :id AND seats_available >= :n AND starts_at > now() AND deleted_at IS NULL RETURNING ticket_price`. Booking insert in the same transaction. |
| Rejected booking | Seats never change. |
| Price | Copied onto the booking at booking time. Later price changes don't touch existing bookings. |
| Idempotency | Same user + same `Idempotency-Key` returns the original booking (200) and takes no seats. No header: normal booking. |
| Cancel | One `UPDATE bookings ... WHERE id = :id AND user_id = :me AND status = 'confirmed'` plus an event-not-started check, then seats returned in the same transaction. Two parallel cancels return the seats once. |
| Started events | Can't be booked or cancelled. `can_book` / `can_cancel` are computed by the server. |
| Creating or editing an event | `starts_at` must be in the future. Seats only change through add-seats, booking and cancelling. |
| Deleting an event | Soft delete (`deleted_at`). Blocked with 409 while pending or confirmed bookings exist. |
| First admin | `python -m app.seed_admin` reads `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`. Register always creates a normal user. |
| Cancelling someone else's booking | 403 |
| Admins booking | Allowed |
| Sold out | `can_book` is false; the UI shows "Sold out". |
| Login errors | Wrong password and unknown email return the same 401. |

## v2: payments

`PAYMENTS_PROVIDER` is `none` (default; bookings confirm at once, exactly as v1) or `razorpay`
(`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, test-mode keys). Free listings always confirm at once.

Booking states: `pending_payment → confirmed | expired`, `confirmed → cancelled`. Refund states: `pending → processed`.

| Step | How it stays correct |
| --- | --- |
| Book | The v1 seat UPDATE, then insert the booking as `pending_payment` with `expires_at = now + 10 min` and `amount_paise`, and **commit**. Only then create the Razorpay order (`receipt` = booking id, amount from the booking). Then `UPDATE bookings SET provider_order_id = :o WHERE id = :b AND provider_order_id IS NULL`. No network call ever runs while the event row is locked. |
| Order call fails | The booking is expired at once in a new transaction (seats return) and the request gets 503 PAYMENT_UNAVAILABLE. |
| Hold abuse | One `pending_payment` booking per user per event (partial unique index), at most 10 tickets. A second attempt gets 409 PAYMENT_PENDING with the booking id so the UI can resume it. |
| Idempotent repeat | Returns the same booking and the same order, never a new one. |
| Verify | Signature = HMAC-SHA256(`stored_order_id + "|" + payment_id`, key secret), compared in constant time. Then `record_captured_payment()` in one transaction: insert the payment (`ON CONFLICT (provider_payment_id) DO NOTHING`) and `UPDATE bookings SET status = 'confirmed' WHERE id = :b AND status = 'pending_payment' AND provider_order_id = :o` with the event not started. Verify never reads `expires_at`. |
| Paid but can't confirm | If the payment can't confirm its own booking (expired, cancelled, event started), the same transaction inserts a pending refund. Seats are never re-grabbed. The API answers 409 HOLD_EXPIRED. |
| Expiry | `UPDATE bookings SET status = 'expired'` for `pending_payment` rows past `expires_at`, picked with `FOR UPDATE SKIP LOCKED LIMIT 100`, and their seats returned in the same statement. A booking request first runs it for its own event only. `make sweep` runs it for all events. |
| Cancel a paid booking | The v1 cancel UPDATE, seat return and a pending refund row in one transaction. After commit, the request calls the refund API and marks the row `processed`; a failure leaves it `pending`. |
| `make sweep` | 1. Reconcile: for bookings with an order that are pending, or expired/cancelled in the last 7 days with no payment recorded, fetch the order's payments from Razorpay and pass captured ones to `record_captured_payment()`. 2. Expire holds. 3. Retry pending refunds, first checking the payment's existing refunds so nothing is refunded twice. This covers "paid, then closed the tab" without a webhook. |

Tests never call Razorpay: the gateway is a Protocol with a fake, and the Razorpay adapter is tested against
recorded responses through `httpx.MockTransport`.

## v2: imported listings

`python -m app.imports <source>` upserts listings by `(source, external_id)`. A listing that already has
bookings keeps its price, times and route (reported as skipped). Manual listings are never touched.
Outside data is fetched only by this command, never while serving a request.

| Category | Source | Real fields | Generated fields |
| --- | --- | --- | --- |
| Movies | TMDB `now_playing`, region IN (`TMDB_API_KEY`). Credit: "This product uses the TMDB API but is not endorsed or certified by TMDB." | title, release date, TMDB id | cinema, showtimes, price, seats |
| Trains | Indian Railways timetable CSV from data.gov.in (`TRAINS_CSV`) | train number and name, stations, departure and arrival times | dates (next 7 days), price, seats |
| Flights | Duffel test mode offer requests (`DUFFEL_TOKEN`) | airports, times, flight number (the airline is Duffel's fictional test airline) | price in INR, seats |
| Buses | Sample routes file in the repo | city names | everything else |

Generated values are deterministic (seeded from the external id), so re-running an import changes nothing.
