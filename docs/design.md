# Sanchara design

The full write-up, with diagrams, lives in Notion. This file is the version that ships with the code,
and it is the source of truth for endpoints, status codes, error codes and edge cases.

## Goal

An event ticket booking system where a booking is never wrong: no oversold seats, no double bookings
on retry, no seats returned twice on cancel. The database enforces each guarantee, and a test proves each one.

Out of scope: payments, seat maps, waitlists, emails, refresh tokens, caching layers, load testing, deployment.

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
  bookings/    book, my bookings, cancel
```

Each feature has `router.py` (HTTP only), `service.py` (business rules), `repository.py` (SQL),
`schemas.py` (Pydantic) and `models.py` (SQLAlchemy). Services depend on repository Protocols.

## Data model

| Table | Columns | Guarantees |
| --- | --- | --- |
| users | id (uuid), name, email, password_hash, role (`user` / `admin`), created_at | email unique, stored lowercase |
| events | id (uuid), code, name, venue, category (`concert` / `conference` / `sports` / `theatre`), starts_at (timestamptz), ticket_price (numeric 10,2), seats_available (int), deleted_at, created_at, updated_at | code unique; `CHECK (seats_available >= 0)`; `CHECK (ticket_price >= 0)`; indexes on starts_at and category |
| bookings | id (uuid), user_id → users, event_id → events, tickets (int), unit_price, total_price (numeric 10,2), status (`confirmed` / `cancelled`), booked_at, cancelled_at, idempotency_key (nullable) | `CHECK (tickets > 0)`; `UNIQUE (user_id, idempotency_key)`; index on (user_id, booked_at) |

All times are stored in UTC. Money is NUMERIC / `Decimal`, never float.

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
| 409 | `EVENT_HAS_BOOKINGS` | Deleting an event with confirmed bookings |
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
| POST /api/events/{id}/book | user | 201 booking (200 on an idempotent repeat) | 404, 409 NOT_ENOUGH_SEATS, 409 EVENT_STARTED, 422 |
| GET /api/bookings/me | user | 200 own bookings, newest first, each with `can_cancel` and an event summary | 401 |
| POST /api/bookings/{id}/cancel | booking owner | 200 booking with status `cancelled` | 403, 404, 409 ALREADY_CANCELLED, 409 EVENT_STARTED |
| GET /api/health | anyone | 200 `{"status": "ok", "database": "ok"}` | 503 when the database is unreachable |

### Request bodies

- Register: `{"name", "email", "password"}`. Password at least 8 characters. Any `role` field is ignored.
- Login: `{"email", "password"}`.
- Create event: `{"code", "name", "venue", "category", "starts_at", "ticket_price", "seats_available"}`.
- Update event: any of `code, name, venue, category, starts_at, ticket_price`. A `seats_available` field is rejected with 422.
- Add seats: `{"seats": n}`, a whole number of at least 1.
- Book: `{"tickets": n}`, a whole number of at least 1 (`StrictInt`: `"2"` and `2.5` are rejected). Optional `Idempotency-Key` header.

### Search filters

`q` (name), `venue`, `category`, `from`, `to` (dates), `min_price`, `max_price`. All optional and combined with AND.
Name and venue are case-insensitive partial matches. Ranges are inclusive. Dates are calendar days in IST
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
| Deleting an event | Soft delete (`deleted_at`). Blocked with 409 while confirmed bookings exist. |
| First admin | `python -m app.seed_admin` reads `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`. Register always creates a normal user. |
| Cancelling someone else's booking | 403 |
| Admins booking | Allowed |
| Sold out | `can_book` is false; the UI shows "Sold out". |
| Login errors | Wrong password and unknown email return the same 401. |
