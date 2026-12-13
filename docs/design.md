# Sanchara design

The full write-up, with diagrams, lives in Notion. This file is the version that ships with the code,
and it is the source of truth for endpoints, status codes, error codes and edge cases.

## Goal

A ticket booking system for movies, trains, buses and flights where a booking is never wrong: no oversold
seats, no double bookings on retry, no seats returned twice on cancel, and no money taken without either a
ticket or a refund. The database enforces each guarantee, and a test proves each one.

v1 (the Incubyte submission, tag `v1-submission` on `main`) covered events and bookings. v2 (branch `v2`)
adds four categories with routes, listings imported from outside sources, and Razorpay payments.

Out of scope: seat classes (SL/3A, economy/business), berth types, coaches, per-venue seat layouts,
passenger details, multi-segment trips, waitlists, marketing emails, refresh tokens, caching layers, load testing,
deployment, payment webhooks (reconciliation replaces them), partial refunds.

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
  vendors/     vendor applications, admin review, vendor-owned listings, sales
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
| 403 | `VENDOR_NOT_VERIFIED` | A vendor action by someone who isn't a verified vendor |
| 409 | `VENDOR_EXISTS` | Applying again while an application or vendor account exists (only a rejected vendor may re-apply) |
| 409 | `INVALID_VENDOR_TRANSITION` | An admin review move that the vendor's current status doesn't allow |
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

## v2.1: vendors

A business (a cinema, a bus operator, a travel agent) applies to sell on Sanchara; an admin verifies it; a
verified vendor then lists and manages its own movies, trains, buses or flights and sees its sales.

**Data.** `vendors`: id, user_id (UNIQUE → users), business_name, contact_phone, categories (`text[]`,
CHECK subset of movie/train/bus/flight and at least one), status (`pending` / `verified` / `rejected` /
`suspended`), status_reason, reviewed_by (→ users), reviewed_at, created_at, updated_at.
`events.vendor_id` (nullable → vendors, ON DELETE RESTRICT): NULL is a platform listing (admin or import).
`users.role` stays `user` / `admin`; being a vendor is a vendors row, looked up in the database on every
request, never carried in the token, so a suspension takes effect at once.

**Status moves** (each one conditional `UPDATE ... WHERE status = :expected`, anything else is 409
`INVALID_VENDOR_TRANSITION`): pending → verified | rejected; verified → suspended; suspended → verified
(reinstate); rejected → pending (re-apply, same row, reason cleared). Reject and suspend need a reason.
`reviewed_by` / `reviewed_at` keep the latest review only (no history table).

| Action | Guest | User | Pending or rejected | Verified vendor | Suspended | Admin |
| --- | --- | --- | --- | --- | --- | --- |
| Apply | 401 | yes | re-apply only if rejected | 409 | 409 | 403 |
| GET /api/vendor/me | 401 | 404 | yes | yes | yes | 404 |
| Create a listing | 401 | 403 | 403 | in approved categories | 403 | yes (platform listing, existing routes) |
| Edit, delete, add seats | 401 | 403 | 403 | own listings only; others 404 | 403 | any listing (existing routes) |
| Sales | 401 | 403 | 403 | own, aggregates only | read only | — |
| Review vendors | 401 | 403 | 403 | 403 | 403 | yes |
| Book a vendor's listing | 401 | only while the vendor is verified | same | same | same | same |

**Rules.**
- Ownership is part of every SQL statement (`WHERE id = :e AND vendor_id = :v AND deleted_at IS NULL`);
  someone else's listing is 404, not 403, so ids can't be probed. `vendor_id` always comes from the
  database row, never the request body.
- The category rule is checked on create and on the merged result of an update.
- Vendor listings use the same validation as admin ones (route, future start, price), `source = 'manual'`
  and no external id, so imports never touch them. Delete is the same soft delete with the same
  `EVENT_HAS_BOOKINGS` rule. Nobody can reduce seats.
- A suspended vendor's listings are hidden from list and search **and** can't be booked by id (the
  "vendor is verified or there is no vendor" predicate is part of the reserve `UPDATE`). Existing bookings
  stay valid and can still be cancelled. Reinstating shows the listings again. A rejected vendor has none.
- Sales are per listing aggregates of confirmed bookings (bookings, tickets, revenue), soft-deleted listings
  included, and never contain buyer names, emails or booking ids.
- Listings carry `vendor: {"business_name"}` or null, loaded in the same query.
- An admin approves an application as submitted (no partial categories). Event codes are unique across all
  listings, so a taken code is still 409 `EVENT_CODE_TAKEN`.
- Out of scope: payouts (all money goes to the platform's Razorpay account), vendor staff accounts,
  documents/KYC, review history.

| Method and path | Who | Success | Errors |
| --- | --- | --- | --- |
| POST /api/vendor/application | user | 201 vendor (pending) | 403 (admin), 409 VENDOR_EXISTS, 422 |
| GET /api/vendor/me | vendor | 200 vendor | 404 |
| GET /api/vendor/listings | verified vendor | 200 own listings | 403 VENDOR_NOT_VERIFIED |
| POST /api/vendor/listings | verified vendor | 201 listing | 403 VENDOR_NOT_VERIFIED, 409 EVENT_CODE_TAKEN, 422 |
| PUT /api/vendor/listings/{id} | verified vendor | 200 listing | 403, 404, 409, 422 |
| DELETE /api/vendor/listings/{id} | verified vendor | 204 | 403, 404, 409 EVENT_HAS_BOOKINGS |
| POST /api/vendor/listings/{id}/add-seats | verified vendor | 200 listing | 403, 404, 422 |
| GET /api/vendor/sales | verified or suspended vendor | 200 per-listing aggregates and totals | 403 |
| GET /api/admin/vendors?status= | admin | 200 vendors | 403 |
| POST /api/admin/vendors/{id}/verify, /reject, /suspend, /reinstate | admin | 200 vendor | 403, 404, 409 INVALID_VENDOR_TRANSITION, 422 (reason) |

## v2.2: seats

Every listing has a seat layout made from its category's column scheme; there are no per-venue layouts.

| Category | Columns | Labels | Who picks |
| --- | --- | --- | --- |
| movie | 12 (aisle after 6) | rows A, B, C… then seat number: `C5` | the customer, on a seat map |
| bus | 2 + 1 | seat numbers `1`, `2`, `3`… in rows of three | the customer, on a seat map |
| train | 8 per bay | berth numbers `1`…`8`, then `9`… | the server (lowest free) |
| flight | A–F (aisle after C) | row then letter: `14A` | the server (lowest free) |

Rows = ceil(capacity ÷ columns); a label is valid only inside that grid and below capacity.

**Data.** `events.seat_capacity` (backfilled as seats left + live tickets; `CHECK (seats_available <=
seat_capacity)`; add-seats raises both in one UPDATE). `booking_seats (event_id, seat_label, booking_id)`
with primary key `(event_id, seat_label)`: a row exists only while its booking is live
(`pending_payment` or `confirmed`). The booking keeps `seat_labels` (text[]) for the ticket and history.

**Booking.** The request is `{"seats": ["C5", "C6"]}` (1–10 distinct labels; tickets = number of seats)
or `{"tickets": n}` (the server picks the lowest free labels). Inside the booking savepoint, in this order:
the v1 seat-count `UPDATE` (locks the event row), insert the booking (idempotency and one-hold rules
fire here), insert the seat rows. A taken seat raises 409 `SEAT_TAKEN` with `details.taken`; the savepoint
rolls the count back. A label outside the grid, or listed twice, is 422 `INVALID_SEAT`.

**Release.** Cancel, `expire_hold` and the sweeper delete the booking's seat rows in the same statement
or transaction that returns the count, so a seat is freed exactly once. A late payment never re-claims
seats (it is refunded, as before).

**Layout.** `GET /api/events/{id}/seats` → `{"scheme", "rows", "columns", "aisles_after", "seats":
[{"label", "row", "col", "taken"}], "picks": "customer" | "server"}`. Holds count as taken. Deleted
listings and suspended vendors' listings are 404. Never says who holds a seat.

## v2.2: movies grouped by title

`GET /api/movies?q=&limit=&offset=` → one item per title (`lower(name)`) with upcoming shows:
`{"title", "next_show", "from_price", "shows", "cinemas"}`, paginated over titles. Started, deleted and
suspended-vendor shows are left out. Search gains `movie=` (exact title, case-insensitive), used with
`date=` for a movie page. No posters (no poster data exists).

## v2.2: error pop-ups

- The API client raises a window event for **403, 5xx and network errors** unless the request asked to
  handle its own errors. One dialog shows the big status code, a title, one plain sentence, the
  `request_id`, and one action: 403 "Forbidden — your account doesn't have access to this" (Go home),
  500 "Something went wrong — check My bookings before trying again" (Try again), network "You're
  offline" (Try again).
- **401** isn't a pop-up: the client already logs out and sends you to login, which brings you back.
- **409 and 422** stay inline where they happen (a taken seat needs "pick other seats", not a dialog).
- Guarded pages (admin, vendor) show a full-page **403 · Forbidden** instead of a silent redirect, and
  unknown URLs show a full-page **404 · Not found**.
- Dialogs use `role="alertdialog"`, move focus to the action, close on Esc and return focus.

## v2.2: category-first experience

Categories never mix. Each has its own section, theme and flow; shared components only change through
CSS variables set by `data-category` on the section.

- **Shell:** header with Movies, Trains, Buses, Flights and My bookings (account menu for Sell, Vendor,
  Admin, Log out). On phones, those five move to a bottom tab bar. Home is four big tiles and nothing else.
- **Movies** (dark cinema theme, saffron-glow accent): now-showing grid → movie page (title, date strip,
  cinemas with showtime chips that say "Filling fast" / "Sold out" in words) → "How many seats?" →
  seat map ("Screen this way") → review with total and "Seats held till …" → pay → ticket.
- **Trains** (paper, saffron-dark accent, timetable feel: train number, station names, departure —
  duration — arrival), **Buses** (paper, mint accent, operator big; bus seat map), **Flights**
  (white, indigo accent, airport names huge with a duration line): big search card (From ⇄ To, date)
  → journey rows → seats (bus: map; train and flight: how many, seats assigned) → review → pay → ticket.
- Filters beyond From/To/date sit behind one **Filters** button.
- The booking ends on a full-page ticket (movie ticket, train ticket, bus ticket, boarding pass) showing
  the seats; My bookings shows the same tickets.
- Times and prices use tabular numerals; every status is written in words, never colour alone;
  everything respects reduced motion.

## v2.3: real emails, sign-up codes, Google sign-in, 7-day sessions

**Goal.** Only people who control a real inbox get an account. There are two ways to prove it:

- a 6-digit code emailed at sign-up
- Google sign-in, where Google has already verified the email

**Sessions.** Access tokens last 7 days (`JWT_TTL_MINUTES`, default 10080). There are no refresh tokens and no server-side revocation: logging out clears the token from that browser only. This is a known, accepted risk for this project.

**Pending sign-ups.** No `users` row exists until the email is proven. `POST /api/auth/register` writes or replaces a row in `pending_signups`:

| Column | Type | Notes |
| --- | --- | --- |
| `email` | `citext`-style lowercase `varchar(255)` | primary key |
| `name` | | |
| `password_hash` | | |
| `code_hash` | | HMAC-SHA256 of the code, keyed with the JWT secret |
| `code_expires_at` | | now + 10 min |
| `attempts` | `int` | guesses against the current code |
| `created_at` | | |

Sending is throttled per email in its own table, `email_throttle`: `email` (primary key), `last_sent_at`, `sends_on` (date) and `sends_today` (int). The throttle is separate from `pending_signups` so the same limit covers every address: pending sign-ups, existing accounts and unknown emails.

- The `users` table gains `google_sub varchar(255) UNIQUE NULL`. `password_hash` becomes nullable, with a CHECK that every user has a password or a `google_sub`.
- Every existing user stays as they are. They are treated as verified because they were created before this rule.

**Endpoints**

| Method and path | Body | Success | Errors |
| --- | --- | --- | --- |
| `POST /api/auth/register` | `{name, email, password}` | 202 `{"status": "check_inbox"}`, always | 422 validation; 429 `TOO_SOON` (`details.retry_after`); 503 `EMAIL_SEND_FAILED` |
| `POST /api/auth/verify-email` | `{email, code}` | 200 `{access_token, token_type}`: the user is created and logged in | 400 `INVALID_CODE`; 400 `CODE_EXPIRED` |
| `POST /api/auth/resend-code` | `{email}` | 202 `{"status": "check_inbox"}` | 429 `TOO_SOON`; 503 `EMAIL_SEND_FAILED` |
| `POST /api/auth/google` | `{credential}` (Google Identity Services ID token) | 200 `{access_token, token_type}` | 401 `INVALID_GOOGLE_TOKEN`; 409 `GOOGLE_LINK_NOT_ALLOWED`; 503 `GOOGLE_SIGNIN_DISABLED` |
| `POST /api/auth/login` | unchanged | unchanged | unchanged |

**Register**

- If the email already belongs to a user, no code is sent. That person gets an "you already have an account" email instead, and the response is still 202.
- Registering again for a pending email replaces the name and password, and sends a fresh code.

**Verify**

- An unknown email gets the same 400 `INVALID_CODE` as a wrong code.
- A code expires after 10 minutes. After 5 wrong guesses it is dead (`CODE_EXPIRED`) and a new code is needed.
- Each guess is checked and counted in one conditional `UPDATE ... RETURNING`, so parallel guesses can't skip the limit.
- Codes are compared with `hmac.compare_digest`.

**Login**

- Login is unchanged: an email with no user, including a pending sign-up, gets the generic 401.
- A Google-only user (no password) also gets the generic 401. bcrypt still runs against a dummy hash so the timing is the same.

**Throttling and sending**

- A new code is sent at most once every 60 seconds and at most 5 times a day per email. Beyond that the response is 429 `TOO_SOON`.
- The same throttle applies to emails that don't exist, so the responses reveal nothing.
- Across all emails, at most `EMAIL_DAILY_CAP` mails (default 400) are sent per UTC day, counted in `email_sends(day, sent)` with an atomic upsert. This protects the Gmail quota.
- Mail is sent only after the database commit, through an `EmailSender` Protocol:
  - `console`: logs the mail; the default in dev and tests
  - `smtp`: stdlib `smtplib`, STARTTLS, 10-second timeout; set up with `EMAIL_PROVIDER`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`
- If the send fails, the API returns 503 `EMAIL_SEND_FAILED` and the user can resend.

**Google sign-in**

- The ID token is verified through a `GoogleVerifier` Protocol. The real verifier uses the `google-auth` library, with `aud = GOOGLE_CLIENT_ID` and `iss` set to `accounts.google.com`.
- The token must have `email_verified: true`; otherwise 401.
- The user is found by `google_sub` first.
- Failing that, an existing user with the same lowercased email is linked only if:
  - the email is `@gmail.com` or the token has an `hd` (Google Workspace) claim
  - the user is not an admin
- Otherwise the response is 409 `GOOGLE_LINK_NOT_ALLOWED`. Linking never changes a user's role.
- If there is no user, a new `user` is created with no password.
- Any pending sign-up for that email is deleted.
- With no `GOOGLE_CLIENT_ID` configured, the endpoint returns 503 and the frontend hides the button.

**Frontend**

- Register leads to `/verify-email?email=…`. That page has one 6-digit code field (`autocomplete="one-time-code"`), a Verify button and a "Resend code" button with a 60-second countdown.
- Code errors are 400s and show inline.
- "Continue with Google" appears on the login and register pages only when `VITE_GOOGLE_CLIENT_ID` is set. It loads Google's script from `accounts.google.com/gsi/client`.

## v2.4: booked pop-up and email, a tidier My bookings, a landing page

**Confirmation email.**

- The confirmation email is **at-least-once**, not exactly-once: SMTP can't promise exactly-once.
- `bookings` gains two columns: `confirmation_claimed_at` and `confirmation_sent_at`, both `timestamptz NULL`.
- After a confirmation **commits**, the router schedules `send_confirmation(booking_id)` as a background task. It runs after the response, in its own session, so the 201/200 never waits on SMTP. The three router-level hooks are: book (payments off), payment verify, and the sweeper after reconcile.
- The task claims the email in one statement: `UPDATE bookings SET confirmation_claimed_at = now() WHERE id = :id AND status = 'confirmed' AND confirmation_sent_at IS NULL AND (confirmation_claimed_at IS NULL OR confirmation_claimed_at < now() - interval '10 minutes') RETURNING ...`. It then commits and sends.
- **Send succeeds:** `confirmation_sent_at = now()`.
- **Send fails, or the daily cap is reached:** `confirmation_claimed_at = NULL`, so a later attempt can take it.
- **Sweep retry:** `make sweep` gains an email step that runs whether or not payments are configured. It retries confirmed bookings for events that haven't started, have no `confirmation_sent_at`, and either no claim or a claim older than 10 minutes. Up to 50 per run.
- A failed email never fails or rolls back a booking. Cancelled or expired bookings are never mailed, because the claim requires `status = 'confirmed'`.
- **Email content:**
  - subject: "Your flight is booked: 6E 2134" (show, train, bus or flight)
  - name, venue, date and time (IST)
  - seats ("berths" for trains)
  - tickets and total
  - booking ref (first 8 characters of the id)
  - a link to My bookings
- **Privacy:** sender logs mask the address (`s•••@gmail.com`) and never log message bodies.

**Booked pop-up.**

- When BookFlow reaches a confirmed booking (straight away, or after paying), a `role="dialog"` modal shows a check mark and a headline in the category's own words:
  - "Yay! Your flight is booked"
  - "Your show is booked"
  - "Your train is booked"
  - "Your bus is booked"
- Below the headline: the summary, "A copy is on its way to your inbox.", and two buttons:
  - **View ticket**: focused by default; closes the modal to show the ticket behind it
  - **My bookings**
- Esc closes the modal and focus stays inside it. The check mark animates only without `prefers-reduced-motion`. The JWT carries no email address.

**My bookings.**

- `GET /api/bookings/me` takes `when=upcoming|past`; without it, all bookings are returned as before.
  - **upcoming:** status `pending_payment` or `confirmed`, and the event hasn't started
  - **past:** everything else
- Both are decided by the server's clock. Each page reports its own `total`.
- **The page:**
  - tabs **Upcoming** and **Past & cancelled**, each with its count
  - one compact row per booking: date block, name and venue, seats (more than 6 shown as "A1, A2, A3 +7 more", with the full list in the accessible name), total, and status in words
  - the booking ref is visible on the row
  - opening a row shows the full ticket with **Pay now** and **Cancel**. A pending row also shows **Pay now** inline.
- **Header:** Sell on Sanchara, Admin and Log out move into an account menu (a button with the user's initial). The phone tab bar says "Bookings", with a ticket icon.

**Landing page.**

- `/` is public. Visitors see a landing page; logged-in users see the four category tiles.
- **The landing page:**
  - hero with **Get started** (`/register`) and **Log in**
  - the four categories as display cards
  - "How it works" in three steps
  - one line on why it's safe: seats can't be double-booked
  - a closing call to action
- Browsing stays behind login, as before. The landing page is the front door.

## v2.5: security hardening (from the full-repository review)

An independent review found these problems. Each one becomes a ticket with its tests written first.

**Sign-up can't be hijacked.** `POST /api/auth/verify-email` now takes `{email, code, password}`. The account is created only if the code is right **and** the password matches the one stored for the pending sign-up; a wrong password counts as a wrong guess (400 `INVALID_CODE`).

Why: registering again still replaces a pending sign-up's password and sends a new code. Without the password check, an attacker could re-register your address with their own password while you were verifying, and you'd unknowingly create the account with their password. Now the owner of the inbox can't create an account with a password they don't know, and the attacker can't finish without the code. The frontend carries the password from Register to the verify page in memory, and asks for it again after a refresh.

**Rate limits.** A `rate_limits(key, window_start, hits)` table is updated with one atomic upsert per request. Going over a limit returns 429 `TOO_MANY_ATTEMPTS` with `details.retry_after`.

| Endpoint | Limit |
| --- | --- |
| Login: failures per email | 10 per 15 min |
| Login: attempts per client IP | 30 per 15 min |
| Verify-email and Google sign-in, per IP | 30 per 15 min |
| Register and resend, per IP | 10 per hour |

The client IP is the socket peer (`request.client.host`). Behind a proxy, it should come from a header the proxy sets; that isn't configured here.

**The email allowance is split.** `EMAIL_DAILY_CAP` (400) is now shared between two kinds of email: sign-up codes can use at most `EMAIL_CODE_SHARE` (300) of it, and ticket emails always have the rest. Spamming sign-ups can't block ticket emails, and per-IP limits make the code share hard to exhaust.

**No line breaks in listing text.** `name`, `venue`, `origin`, `destination` and `operator` reject control characters (422). Ticket emails also strip them from the subject. In the email retry job, any error on one booking releases its claim and moves on, so a single bad booking can't stop the others.

**Passwords are at most 72 bytes** (bcrypt's limit). Anything longer is a 422 on `password`, never a 500.

**Secrets are checked at startup.**

- The API refuses to start if `JWT_SECRET` is shorter than 32 characters or is the example value.
- Sign-up codes use their own key, derived from the JWT secret with HMAC (`"sanchara/signup-codes"`).
- `seed_admin` refuses an `ADMIN_PASSWORD` shorter than 12 characters or equal to the example.

**Log out everywhere.** `users.tokens_valid_after timestamptz NULL`. Every request rejects a token issued (`iat`) before that time, with 401. `POST /api/auth/logout-all` sets it to now, which ends every session on every device; the account menu has a button for it. Tokens now carry `iat` with microsecond precision (`iat_us`), so a token issued in the same second as a logout-all is still told apart.

**Security headers on every API response:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `/api/auth/*`. `/docs` and `/openapi.json` are served only when `EXPOSE_DOCS=true` (off by default since TB-94; `.env.example` turns it on for local work).

**No seat hoarding.** A user can hold at most 3 unpaid bookings across all shows at once; a 4th is 409 `TOO_MANY_HOLDS`. Gmail addresses are compared in their canonical form, without dots or a `+tag` in the local part and with `googlemail.com` treated as `gmail.com`. This is stored as `users.email_canonical` (unique), so `a.sha+1@gmail.com` is the same person as `asha@gmail.com`. Signing up with an alias of an existing account sends the "you already have an account" email, and every alias of an address shares that address's one resend limit, because the throttle is keyed on the canonical form. A pending sign-up doesn't need its own canonical column: the unique `users.email_canonical` already stops a second account at verify time.

**Smaller fixes**

- **Idempotency-Key:** the same key with a different show, count or seats is 422 `IDEMPOTENCY_KEY_REUSED`, instead of silently returning the old booking.
- **Request ids:** `X-Request-ID` is used only if it matches `[A-Za-z0-9._-]{1,64}`; otherwise a new id is generated.
- **Other people's bookings:** cancelling or paying for one returns 404, the same as a booking that doesn't exist.
- **Google keys:** the Google verifier reuses one cached HTTP session to fetch Google's keys.
- **Seat race test:** a test fires two parallel requests for the same seat labels and expects exactly one 201 and one 409 `SEAT_TAKEN`.

**Changes after an independent check of the v2.5 fixes (TB-94)**

- **Login limits:** failed logins are counted per **email and IP** (10 per 15 minutes), with an email-only ceiling of 100 per 15 minutes. Before, ten wrong guesses from anywhere could lock the real owner out.
- **Gmail aliases:** login and Google sign-in look an account up by its canonical address, like sign-up does. Before, Google sign-in for `asha@gmail.com` failed with a 409 against an existing `a.sha@gmail.com`.
- **Register timing:** register always runs bcrypt, including for an address that already has an account, so its timing doesn't reveal that the account exists.
- **Pending sign-ups:** while a sign-up's code is still live, registering again changes nothing and sends nothing. Only after the code lapses can a new sign-up replace it. Someone else can no longer cancel your sign-up or use up your daily sends.
- **Replays:** a booking request rechecks its Idempotency-Key after taking the per-user lock, so a parallel replay returns the original booking instead of tripping the hold limits.
- **`EXPOSE_DOCS`:** defaults to off. `.env.example` turns it on for local work.
- **`seed_admin`:** refuses an admin password over 72 bytes with a clear message.

