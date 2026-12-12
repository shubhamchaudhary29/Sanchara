# Tickets

Work them strictly in this order. Each ticket branches from an up-to-date base branch (`main` for TB-1 to
TB-24, `v2` from TB-25 on), and its PR is merged into that base (with a merge commit) once CI is green,
before the next ticket starts. `main` is frozen as the Incubyte submission.

Jira: https://shubhammchaudharyyy.atlassian.net/browse/KAN-m, where m = n + 10.

## TB-1 · KAN-11 · Project setup: FastAPI, Compose, settings, Alembic, test harness, CI

- Branch: `chore/TB-1-project-setup-fastapi-compose`
- PR base: `main`
- Category: Setup · Priority: Must · Sprint 1

FastAPI app factory, Docker Compose with Postgres 16, settings from env vars (`DATABASE_URL`, `JWT_SECRET`), Alembic, and pytest with a rollback fixture plus a separate concurrency database. GitHub Actions runs ruff and pytest against a Postgres service.

- [ ] `GET /api/health` returns 200
- [ ] The app refuses to start without `JWT_SECRET`
- [ ] CI runs on every PR

## TB-2 · KAN-12 · One error format and exception handlers

- Branch: `feat/TB-2-one-error-format-and`
- PR base: `main`
- Category: Setup · Priority: Must · Sprint 1

Map domain errors (not found, conflict, forbidden, rule broken) to status codes in one place. Reshape 422s to the same format.

- [ ] Test: a validation error has the standard shape
- [ ] Test: an unhandled error returns 500 with no traceback

## TB-3 · KAN-13 · User model and admin seed command

- Branch: `feat/TB-3-user-model-and-admin`
- PR base: `main`
- Category: Auth · Priority: Must · Sprint 1

`users` table and bcrypt hashing. `python -m app.seed_admin` creates the admin from env vars.

- [ ] Test: the password hash verifies
- [ ] Test: email is unique regardless of case
- [ ] `python -m app.seed_admin` creates the admin from `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` and does nothing if it already exists

## TB-4 · KAN-14 · Register

- Branch: `feat/TB-4-register`
- PR base: `main`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: 201 returns the user without the hash
- [ ] Test: a duplicate email gives 409
- [ ] Test: a role field in the body is ignored

## TB-5 · KAN-15 · Login with JWT

- Branch: `feat/TB-5-login-with-jwt`
- PR base: `main`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: valid login returns a token
- [ ] Test: wrong password and unknown email give the same 401

## TB-6 · KAN-16 · Auth guards: logged in and admin

- Branch: `feat/TB-6-auth-guards-logged-in`
- PR base: `main`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: a missing, expired or tampered token gives 401
- [ ] Test: a normal user on an admin route gets 403

## TB-7 · KAN-17 · Event model with database constraints

- Branch: `feat/TB-7-event-model-with-database`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 1

`events` table with CHECK constraints, a unique code, `deleted_at`, and indexes on `starts_at` and `category`.

- [ ] Test: the database rejects negative seats
- [ ] Test: the database rejects a duplicate code

## TB-8 · KAN-18 · Create event

- Branch: `feat/TB-8-create-event`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 1

- [ ] Test: an admin creates an event
- [ ] Test: a duplicate code gives 409 (caught from the constraint, no check-then-insert)
- [ ] Test: a past start time gives 422
- [ ] Test: a normal user gets 403

## TB-9 · KAN-19 · List upcoming events

- Branch: `feat/TB-9-list-upcoming-events`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 1

Soonest first; limit defaults to 20, max 100.

- [ ] Test: past and deleted events are hidden
- [ ] Test: results are sorted by start time
- [ ] Test: the limit is capped
- [ ] Test: `can_book` is false when sold out

## TB-10 · KAN-20 · Update event

- Branch: `feat/TB-10-update-event`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 1

- [ ] Test: an admin updates the details
- [ ] Test: changing to a code that's taken gives 409
- [ ] Test: seats can't be changed here
- [ ] Test: an unknown id gives 404

## TB-11 · KAN-21 · Search events

- Branch: `feat/TB-11-search-events`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 2

- [ ] Tests: one for each filter (name, venue, category, dates, price), and one with filters combined
- [ ] Test: from after to, or min above max, gives 422

## TB-12 · KAN-22 · Booking model with price snapshot

- Branch: `feat/TB-12-booking-model-with-price`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

`bookings` table with a unit price snapshot, status, and `UNIQUE(user_id, idempotency_key)`.

- [ ] Test: the database rejects zero tickets

## TB-13 · KAN-23 · Book tickets: rules and validation

- Branch: `feat/TB-13-book-tickets-rules-and`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

StrictInt ticket count. Written the simple way first, so TB-14's race test fails against it.

- [ ] Test: 0, -1, 2.5, "2" and null give 422
- [ ] Test: more tickets than seats left gives 409, and seats don't change
- [ ] Test: a started event gives 409
- [ ] Test: the total uses the price at booking time

## TB-14 · KAN-24 · Atomic seat reservation and concurrency test

- Branch: `feat/TB-14-atomic-seat-reservation-and`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

Replace TB-13's read-check-write with the single conditional UPDATE.

- [ ] Test, red first: 50 threads each book 1 ticket for an event with 10 seats. Exactly 10 bookings succeed, and seats end at 0.

## TB-15 · KAN-25 · Optional Idempotency-Key

- Branch: `feat/TB-15-optional-idempotency-key`
- PR base: `main`
- Category: Booking · Priority: Should · Sprint 2

- [ ] Test: a repeat with the same key returns the same booking, and seats drop only once
- [ ] Test: two parallel requests with the same key create one booking
- [ ] Test: a request with no header works normally

## TB-16 · KAN-26 · Add seats

- Branch: `feat/TB-16-add-seats`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: an admin adds seats with an atomic increment
- [ ] Test: 0, negative or decimal gives 422
- [ ] Test: a normal user gets 403

## TB-17 · KAN-27 · My bookings

- Branch: `feat/TB-17-my-bookings`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: only your own bookings, newest first
- [ ] Test: `can_cancel` is correct

## TB-18 · KAN-28 · Cancel booking

- Branch: `feat/TB-18-cancel-booking`
- PR base: `main`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: the owner cancels, and the seats come back
- [ ] Test: another user gets 403
- [ ] Test: cancelling twice gives 409
- [ ] Test: cancelling after the event starts gives 409
- [ ] Test: two parallel cancels return the seats once

## TB-19 · KAN-29 · Delete event (soft delete)

- Branch: `feat/TB-19-delete-event-soft-delete`
- PR base: `main`
- Category: Events · Priority: Must · Sprint 2

- [ ] Test: soft delete hides the event from lists
- [ ] Test: confirmed bookings block the delete with 409
- [ ] Test: an event with only cancelled bookings can be deleted

## TB-20 · KAN-30 · Frontend setup, API client, login and register

- Branch: `feat/TB-20-frontend-setup-api-client`
- PR base: `main`
- Category: Frontend · Priority: Must · Sprint 2

Vite, React, TypeScript, Tailwind, router, auth context, and one API client that reads the error format and logs out on 401.

- [ ] Login and register forms with inline errors
- [ ] Test: an expired token sends you to login
- [ ] Backend allows the frontend origin via CORS (`CORS_ORIGINS` setting, default `http://localhost:5173`)
- [ ] `npm run lint`, `npm run build` and `npm test` (Vitest, `vitest run`) all pass, because CI runs exactly these

## TB-21 · KAN-31 · Events page with search and filters

- Branch: `feat/TB-21-events-page-with-search`
- PR base: `main`
- Category: Frontend · Priority: Must · Sprint 2

Event cards, search with a 300 ms debounce, filters kept in the URL, loading, empty and error states.

- [ ] Shows times in local time and prices in ₹

## TB-22 · KAN-32 · Booking dialog and My Bookings

- Branch: `feat/TB-22-booking-dialog-and-my`
- PR base: `main`
- Category: Frontend · Priority: Must · Sprint 2

Ticket stepper with a live total. Book is disabled while the request is in flight and when `can_book` is false.

- [ ] Test: the button says "Sold out" or "Started" and is disabled
- [ ] Test: Cancel only shows when `can_cancel` is true

## TB-23 · KAN-33 · Admin panel

- Branch: `feat/TB-23-admin-panel`
- PR base: `main`
- Category: Frontend · Priority: Must · Sprint 2

Event table, one form for create and edit, delete with a confirm step (shows the 409 message when bookings exist), and add seats.

## TB-24 · KAN-34 · README, screenshots, test report, My AI Usage, prompts

- Branch: `docs/TB-24-readme-screenshots-test-report`
- PR base: `main`
- Category: Docs · Priority: Must · Sprint 3

- [ ] Setup steps for the backend and frontend
- [ ] Screenshots
- [ ] Test report: `pytest --cov` output and Vitest results
- [ ] "My AI Usage" section, including that the design was AI-assisted
- [ ] Raw chat exports in `prompts/`
- [ ] Public repo link submitted

# v2

## TB-25 · KAN-35 · v2 design, tickets and branching rules

- Branch: `docs/TB-25-v2-design-tickets-branching`
- PR base: `v2`
- Category: Docs · Priority: Must · v2

Update `docs/design.md` for v2 (categories, routes, payments, imports), add TB-25 to TB-41 here, change the branching rule in `CLAUDE.md`, and add `v2` to the CI push trigger.

- [ ] design.md no longer lists payments as out of scope
- [ ] CI is green on the PR into `v2`

## TB-26 · KAN-36 · Categories: movie, train, bus, flight with route fields

- Branch: `feat/TB-26-categories-and-route-fields`
- PR base: `v2`
- Category: Events · Priority: Must · v2

New category values, route columns, `source`/`external_id`, the category CHECK and the price CHECK. The migration refuses to run while old-category rows exist and has a real downgrade. Seed and existing tests updated.

- [ ] Test: a train without destination gives 422
- [ ] Test: arrives_at not after starts_at gives 422
- [ ] Test: category `concert` gives 422
- [ ] Test: the database rejects a movie row with a route
- [ ] Migration upgrade/downgrade on an empty DB; refuses with old rows

## TB-27 · KAN-37 · Search by category, route and date

- Branch: `feat/TB-27-search-by-route-and-date`
- PR base: `v2`
- Category: Events · Priority: Must · v2

`origin`, `destination` and `date` filters.

- [ ] Test: filter by category returns only that category
- [ ] Test: origin/destination match ignoring case
- [ ] Test: date returns departures on that IST day only
- [ ] Test: filters combine

## TB-28 · KAN-38 · Frontend: category tabs, route cards, admin route fields

- Branch: `feat/TB-28-frontend-category-tabs`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2

Types, category tabs, route cards, route filters, admin route fields.

- [ ] Test: picking a tab filters the list by category
- [ ] Test: a train card shows route and times
- [ ] Test: admin form shows route fields only for transport categories

## TB-29 · KAN-39 · Import framework, upsert and bus sample source

- Branch: `feat/TB-29-import-framework-and-upsert`
- PR base: `v2`
- Category: Imports · Priority: Must · v2

`CatalogSource` protocol, `ImportService` upsert by (source, external_id), CLI, bus sample source.

- [ ] Test: first run creates N listings
- [ ] Test: rerun creates 0 and reports N unchanged
- [ ] Test: a listing with bookings keeps its price, time and route and is reported as skipped
- [ ] Test: manual rows are never touched

## TB-30 · KAN-40 · Movies from TMDB now playing

- Branch: `feat/TB-30-movies-from-tmdb`
- PR base: `v2`
- Category: Imports · Priority: Must · v2

TMDB source from a recorded fixture; generated cinema, showtimes, price and seats; TMDB credit in the UI.

- [ ] Test: the fixture parses into listing drafts
- [ ] Test: generated showtimes and prices are deterministic per movie
- [ ] Test: a missing key gives a clear error
- [ ] TMDB attribution line in the footer

## TB-31 · KAN-41 · Trains from the data.gov.in timetable

- Branch: `feat/TB-31-trains-from-timetable`
- PR base: `v2`
- Category: Imports · Priority: Must · v2

CSV source; one listing per train per day for the next 7 days.

- [ ] Test: rows parse into one listing per train per day
- [ ] Test: an overnight arrival rolls to the next day
- [ ] Test: bad rows are skipped and counted

## TB-32 · KAN-42 · Flights from Duffel test mode

- Branch: `feat/TB-32-flights-from-duffel`
- PR base: `v2`
- Category: Imports · Priority: Must · v2

Duffel offer requests for a few Indian routes; schedule only, INR price and seats generated.

- [ ] Test: offer slices parse into listing drafts
- [ ] Test: duplicate offers for the same flight collapse to one external_id
- [ ] Test: a missing token gives a clear error

## TB-33 · KAN-43 · Booking states, payments and refunds tables

- Branch: `feat/TB-33-booking-states-and-payment`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Widen status, new states and columns, payments and refunds tables, one pending hold per user per event, max 10 tickets, `PAYMENTS_PROVIDER=none` keeps v1 behaviour.

- [ ] The whole v1 suite stays green with provider none
- [ ] Test: soft delete is blocked by a pending booking
- [ ] Test: a second pending booking for the same event gives 409 PAYMENT_PENDING
- [ ] Test: more than 10 tickets gives 422
- [ ] Migration upgrade/downgrade

## TB-34 · KAN-44 · Payment gateway: Razorpay adapter, signatures and fake

- Branch: `feat/TB-34-payment-gateway-razorpay`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Gateway Protocol, signature check as a pure function, Razorpay adapter over httpx, fake gateway, paise conversion.

- [ ] Test: a known signature vector passes; a tampered one fails
- [ ] Test: ₹499.50 becomes 49950 paise; fractional paise are rejected
- [ ] Test: order and refund responses parse from recorded fixtures
- [ ] Test: a Razorpay error becomes a gateway error

## TB-35 · KAN-45 · Book creates a seat hold and a payment order

- Branch: `feat/TB-35-book-creates-hold-and`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Hold committed before the order call; order id stored; free events confirm directly.

- [ ] Test: the hold is committed before the order call
- [ ] Test: an order failure expires the booking, restores seats and returns 503
- [ ] Test: a free event confirms directly with payment null
- [ ] Test: an idempotent retry returns the same booking and the same order

## TB-36 · KAN-46 · Expire unpaid holds and return seats

- Branch: `feat/TB-36-expire-unpaid-holds`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Expiry statement with SKIP LOCKED; per-event sweep before booking; `make sweep`.

- [ ] Test: an expired hold releases its seats once
- [ ] Test: booking a sold-out event works after a hold there expires
- [ ] Test: two concurrent sweepers release seats exactly once

## TB-37 · KAN-47 · Verify payment and confirm booking

- Branch: `feat/TB-37-verify-payment`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Verify endpoint and `record_captured_payment()`.

- [ ] Test: a valid payment confirms the booking
- [ ] Test: a bad signature gives 400 BAD_SIGNATURE and changes nothing
- [ ] Test: verifying twice is idempotent (one payment row)
- [ ] Test: verify after the hold expired gives 409 HOLD_EXPIRED and a refund row
- [ ] Test: verify racing the sweeper leaves exactly one outcome and the seats add up

## TB-38 · KAN-48 · Cancel a paid booking with a refund

- Branch: `feat/TB-38-cancel-with-refund`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Refund row in the cancel transaction, API call after commit, retry in sweep.

- [ ] Test: the refund row is created in the cancel transaction
- [ ] Test: double cancel creates one refund
- [ ] Test: an API failure leaves the refund pending and the cancel still succeeds
- [ ] Test: a retry finds an existing refund and doesn't refund twice

## TB-39 · KAN-49 · Reconcile payments in make sweep

- Branch: `feat/TB-39-reconcile-payments`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Reconcile, expire and retry refunds in one command.

- [ ] Test: a captured payment on a pending booking confirms it
- [ ] Test: a captured payment on an expired booking creates a refund
- [ ] Test: a second run changes nothing

## TB-40 · KAN-50 · Frontend: Razorpay checkout and payment states

- Branch: `feat/TB-40-frontend-razorpay-checkout`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2

Checkout, verify, resume a pending booking, expired and refund states.

- [ ] Test: checkout opens with the order id and amount from the server
- [ ] Test: success calls verify and shows the confirmed booking
- [ ] Test: a pending booking shows a resume button; PAYMENT_PENDING resumes it
- [ ] Test: expired and refunded bookings render their status

## TB-41 · KAN-51 · v2 README, decision records and data sources table

- Branch: `docs/TB-41-v2-readme-and-adrs`
- PR base: `v2`
- Category: Docs · Priority: Must · v2

README v2 setup, real-vs-generated table, two ADRs, test report.

- [ ] A fresh clone runs following only the README
- [ ] Data sources table marks every generated field
- [ ] Test report numbers match a real run
