# Tickets

Work them strictly in this order. Each branch is created from the previous ticket's branch (a stack),
so every PR's base is the previous ticket's branch (TB-2 starts from `main`, since TB-1 is merged). When a PR is merged, GitHub retargets the next one to `main`.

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
- PR base: `feat/TB-2-one-error-format-and`
- Category: Auth · Priority: Must · Sprint 1

`users` table and bcrypt hashing. `python -m app.seed_admin` creates the admin from env vars.

- [ ] Test: the password hash verifies
- [ ] Test: email is unique regardless of case
- [ ] `python -m app.seed_admin` creates the admin from `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` and does nothing if it already exists

## TB-4 · KAN-14 · Register

- Branch: `feat/TB-4-register`
- PR base: `feat/TB-3-user-model-and-admin`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: 201 returns the user without the hash
- [ ] Test: a duplicate email gives 409
- [ ] Test: a role field in the body is ignored

## TB-5 · KAN-15 · Login with JWT

- Branch: `feat/TB-5-login-with-jwt`
- PR base: `feat/TB-4-register`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: valid login returns a token
- [ ] Test: wrong password and unknown email give the same 401

## TB-6 · KAN-16 · Auth guards: logged in and admin

- Branch: `feat/TB-6-auth-guards-logged-in`
- PR base: `feat/TB-5-login-with-jwt`
- Category: Auth · Priority: Must · Sprint 1

- [ ] Test: a missing, expired or tampered token gives 401
- [ ] Test: a normal user on an admin route gets 403

## TB-7 · KAN-17 · Event model with database constraints

- Branch: `feat/TB-7-event-model-with-database`
- PR base: `feat/TB-6-auth-guards-logged-in`
- Category: Events · Priority: Must · Sprint 1

`events` table with CHECK constraints, a unique code, `deleted_at`, and indexes on `starts_at` and `category`.

- [ ] Test: the database rejects negative seats
- [ ] Test: the database rejects a duplicate code

## TB-8 · KAN-18 · Create event

- Branch: `feat/TB-8-create-event`
- PR base: `feat/TB-7-event-model-with-database`
- Category: Events · Priority: Must · Sprint 1

- [ ] Test: an admin creates an event
- [ ] Test: a duplicate code gives 409 (caught from the constraint, no check-then-insert)
- [ ] Test: a past start time gives 422
- [ ] Test: a normal user gets 403

## TB-9 · KAN-19 · List upcoming events

- Branch: `feat/TB-9-list-upcoming-events`
- PR base: `feat/TB-8-create-event`
- Category: Events · Priority: Must · Sprint 1

Soonest first; limit defaults to 20, max 100.

- [ ] Test: past and deleted events are hidden
- [ ] Test: results are sorted by start time
- [ ] Test: the limit is capped
- [ ] Test: `can_book` is false when sold out

## TB-10 · KAN-20 · Update event

- Branch: `feat/TB-10-update-event`
- PR base: `feat/TB-9-list-upcoming-events`
- Category: Events · Priority: Must · Sprint 1

- [ ] Test: an admin updates the details
- [ ] Test: changing to a code that's taken gives 409
- [ ] Test: seats can't be changed here
- [ ] Test: an unknown id gives 404

## TB-11 · KAN-21 · Search events

- Branch: `feat/TB-11-search-events`
- PR base: `feat/TB-10-update-event`
- Category: Events · Priority: Must · Sprint 2

- [ ] Tests: one for each filter (name, venue, category, dates, price), and one with filters combined
- [ ] Test: from after to, or min above max, gives 422

## TB-12 · KAN-22 · Booking model with price snapshot

- Branch: `feat/TB-12-booking-model-with-price`
- PR base: `feat/TB-11-search-events`
- Category: Booking · Priority: Must · Sprint 2

`bookings` table with a unit price snapshot, status, and `UNIQUE(user_id, idempotency_key)`.

- [ ] Test: the database rejects zero tickets

## TB-13 · KAN-23 · Book tickets: rules and validation

- Branch: `feat/TB-13-book-tickets-rules-and`
- PR base: `feat/TB-12-booking-model-with-price`
- Category: Booking · Priority: Must · Sprint 2

StrictInt ticket count. Written the simple way first, so TB-14's race test fails against it.

- [ ] Test: 0, -1, 2.5, "2" and null give 422
- [ ] Test: more tickets than seats left gives 409, and seats don't change
- [ ] Test: a started event gives 409
- [ ] Test: the total uses the price at booking time

## TB-14 · KAN-24 · Atomic seat reservation and concurrency test

- Branch: `feat/TB-14-atomic-seat-reservation-and`
- PR base: `feat/TB-13-book-tickets-rules-and`
- Category: Booking · Priority: Must · Sprint 2

Replace TB-13's read-check-write with the single conditional UPDATE.

- [ ] Test, red first: 50 threads each book 1 ticket for an event with 10 seats. Exactly 10 bookings succeed, and seats end at 0.

## TB-15 · KAN-25 · Optional Idempotency-Key

- Branch: `feat/TB-15-optional-idempotency-key`
- PR base: `feat/TB-14-atomic-seat-reservation-and`
- Category: Booking · Priority: Should · Sprint 2

- [ ] Test: a repeat with the same key returns the same booking, and seats drop only once
- [ ] Test: two parallel requests with the same key create one booking
- [ ] Test: a request with no header works normally

## TB-16 · KAN-26 · Add seats

- Branch: `feat/TB-16-add-seats`
- PR base: `feat/TB-15-optional-idempotency-key`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: an admin adds seats with an atomic increment
- [ ] Test: 0, negative or decimal gives 422
- [ ] Test: a normal user gets 403

## TB-17 · KAN-27 · My bookings

- Branch: `feat/TB-17-my-bookings`
- PR base: `feat/TB-16-add-seats`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: only your own bookings, newest first
- [ ] Test: `can_cancel` is correct

## TB-18 · KAN-28 · Cancel booking

- Branch: `feat/TB-18-cancel-booking`
- PR base: `feat/TB-17-my-bookings`
- Category: Booking · Priority: Must · Sprint 2

- [ ] Test: the owner cancels, and the seats come back
- [ ] Test: another user gets 403
- [ ] Test: cancelling twice gives 409
- [ ] Test: cancelling after the event starts gives 409
- [ ] Test: two parallel cancels return the seats once

## TB-19 · KAN-29 · Delete event (soft delete)

- Branch: `feat/TB-19-delete-event-soft-delete`
- PR base: `feat/TB-18-cancel-booking`
- Category: Events · Priority: Must · Sprint 2

- [ ] Test: soft delete hides the event from lists
- [ ] Test: confirmed bookings block the delete with 409
- [ ] Test: an event with only cancelled bookings can be deleted

## TB-20 · KAN-30 · Frontend setup, API client, login and register

- Branch: `feat/TB-20-frontend-setup-api-client`
- PR base: `feat/TB-19-delete-event-soft-delete`
- Category: Frontend · Priority: Must · Sprint 2

Vite, React, TypeScript, Tailwind, router, auth context, and one API client that reads the error format and logs out on 401.

- [ ] Login and register forms with inline errors
- [ ] Test: an expired token sends you to login
- [ ] Backend allows the frontend origin via CORS (`CORS_ORIGINS` setting, default `http://localhost:5173`)
- [ ] `npm run lint`, `npm run build` and `npm test` (Vitest, `vitest run`) all pass, because CI runs exactly these

## TB-21 · KAN-31 · Events page with search and filters

- Branch: `feat/TB-21-events-page-with-search`
- PR base: `feat/TB-20-frontend-setup-api-client`
- Category: Frontend · Priority: Must · Sprint 2

Event cards, search with a 300 ms debounce, filters kept in the URL, loading, empty and error states.

- [ ] Shows times in local time and prices in ₹

## TB-22 · KAN-32 · Booking dialog and My Bookings

- Branch: `feat/TB-22-booking-dialog-and-my`
- PR base: `feat/TB-21-events-page-with-search`
- Category: Frontend · Priority: Must · Sprint 2

Ticket stepper with a live total. Book is disabled while the request is in flight and when `can_book` is false.

- [ ] Test: the button says "Sold out" or "Started" and is disabled
- [ ] Test: Cancel only shows when `can_cancel` is true

## TB-23 · KAN-33 · Admin panel

- Branch: `feat/TB-23-admin-panel`
- PR base: `feat/TB-22-booking-dialog-and-my`
- Category: Frontend · Priority: Must · Sprint 2

Event table, one form for create and edit, delete with a confirm step (shows the 409 message when bookings exist), and add seats.

## TB-24 · KAN-34 · README, screenshots, test report, My AI Usage, prompts

- Branch: `docs/TB-24-readme-screenshots-test-report`
- PR base: `feat/TB-23-admin-panel`
- Category: Docs · Priority: Must · Sprint 3

- [ ] Setup steps for the backend and frontend
- [ ] Screenshots
- [ ] Test report: `pytest --cov` output and Vitest results
- [ ] "My AI Usage" section, including that the design was AI-assisted
- [ ] Raw chat exports in `prompts/`
- [ ] Public repo link submitted
