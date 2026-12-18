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

## TB-42 · KAN-52 · Payment hardening from the independent review

- Branch: `fix/TB-42-payment-hardening`
- PR base: `v2`
- Category: Booking · Priority: Must · v2

Six gaps found by an independent review of the payments code (see the PR).

- [ ] Test: your own expired hold doesn't block booking again
- [ ] Test: a failed refund at Razorpay isn't counted as done
- [ ] Test: late payments on expired orders are reconciled for 7 days
- [ ] Test: a retry whose order call fails leaves the first request's hold alone
- [ ] Test: verify refuses a payment Razorpay hasn't captured
- [ ] Test: a non-ASCII signature is a 400

# v2.1: vendors and category visuals

## TB-43 · KAN-53 · Vendor system and category visuals: design and tickets

- Branch: `docs/TB-43-vendor-design-and-tickets`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.1

- [ ] design.md has the vendor section, rule table and error codes
- [ ] tickets.md lists TB-43 to TB-55 with PR base v2
- [ ] CI green

## TB-44 · KAN-54 · Vendors table, apply and my vendor status

- Branch: `feat/TB-44-vendors-apply-and-me`
- PR base: `v2`
- Category: Auth · Priority: Must · v2.1

- [ ] Test: one vendor row per user; unknown category, empty categories and unknown status are rejected by the database
- [ ] Test: a user applies and gets 201 pending
- [ ] Test: applying again gets 409; an admin applying gets 403
- [ ] Test: a rejected vendor re-applies, goes back to pending and the reason is cleared
- [ ] Test: GET /api/vendor/me returns 404 for a non-vendor

## TB-45 · KAN-55 · Admin reviews vendors: verify, reject, suspend, reinstate

- Branch: `feat/TB-45-admin-reviews-vendors`
- PR base: `v2`
- Category: Auth · Priority: Must · v2.1

- [ ] Test: verify records who reviewed and when
- [ ] Test: reject or suspend without a reason gets 422
- [ ] Test: a move that isn't allowed gets 409 INVALID_VENDOR_TRANSITION
- [ ] Test: a non-admin gets 403; admins can list applications by status

## TB-46 · KAN-56 · Verified vendors create listings in their approved categories

- Branch: `feat/TB-46-vendor-creates-listings`
- PR base: `v2`
- Category: Events · Priority: Must · v2.1

- [ ] Test: a pending vendor gets 403 VENDOR_NOT_VERIFIED
- [ ] Test: a category outside the approved list gets 422
- [ ] Test: the listing belongs to the vendor and route and future-start rules still apply

## TB-47 · KAN-57 · Vendors list, edit, delete and add seats to their own listings

- Branch: `feat/TB-47-vendor-manages-own-listings`
- PR base: `v2`
- Category: Events · Priority: Must · v2.1

- [ ] Test: another vendor's or a platform listing gets 404 and stays unchanged
- [ ] Test: changing to an unapproved category gets 422
- [ ] Test: delete with bookings gets 409 EVENT_HAS_BOOKINGS
- [ ] Test: the list returns only the vendor's own listings

## TB-48 · KAN-58 · A suspended vendor's listings are hidden and can't be booked

- Branch: `feat/TB-48-suspended-vendor-listings`
- PR base: `v2`
- Category: Booking · Priority: Must · v2.1

- [ ] Test: hidden from list and search
- [ ] Test: booking one directly by id gets 404 and takes no seats
- [ ] Test: an existing booking can still be cancelled
- [ ] Test: reinstating shows the listings again

## TB-49 · KAN-59 · Vendor sales summary and vendor name on listings

- Branch: `feat/TB-49-vendor-sales-and-name`
- PR base: `v2`
- Category: Events · Priority: Must · v2.1

- [ ] Test: sales count only confirmed bookings on the vendor's own listings, including soft-deleted ones
- [ ] Test: the sales response has no buyer names or emails
- [ ] Test: a vendor listing shows the business name; platform and imported listings show null

# v2.2: category-first redesign

Re-planned on 13 Dec after the owner's feedback; TB-50 to TB-55 were re-scoped before any work started on them.

## TB-50 · KAN-60 · Redesign: category-first flows, seats and error pop-ups (design and tickets)

- Branch: `docs/TB-50-redesign-design-and-tickets`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.2

- [ ] design.md has seats, the movie grouping, error pop-ups and the per-category flows
- [ ] seat maps and seat labels move out of the out-of-scope list
- [ ] tickets.md lists TB-50 to TB-65

## TB-51 · KAN-61 · Seat capacity and seat labels, assigned by the server

- Branch: `feat/TB-51-seat-capacity-and-labels`
- PR base: `v2`
- Category: Database · Priority: Must · v2.2

- [ ] Test: the migration backfills capacity as seats left plus live tickets, and labels for live bookings
- [ ] Test: the same seat can't be held twice; seats left can't exceed capacity
- [ ] Test: a booking by count gets the lowest free seats in the category's layout
- [ ] Test: add seats raises capacity too

## TB-52 · KAN-62 · Book chosen seats

- Branch: `feat/TB-52-book-chosen-seats`
- PR base: `v2`
- Category: Booking · Priority: Must · v2.2

- [ ] Test: booking C5 and C6 confirms them and takes two seats
- [ ] Test: a taken seat gives 409 SEAT_TAKEN with the taken labels and changes nothing
- [ ] Test: a seat outside the layout or listed twice gives 422
- [ ] Test: an idempotent repeat with the same seats returns the same booking

## TB-53 · KAN-63 · Release seats on cancel and expiry, exactly once

- Branch: `feat/TB-53-release-seats-exactly-once`
- PR base: `v2`
- Category: Booking · Priority: Must · v2.2

- [ ] Test: two users racing for one seat: exactly one wins
- [ ] Test: after a cancel the seat can be booked again; a second cancel releases nothing
- [ ] Test: the sweeper frees held seats; two sweepers don't free them twice

## TB-54 · KAN-64 · Seat layout endpoint

- Branch: `feat/TB-54-seat-layout-endpoint`
- PR base: `v2`
- Category: Events · Priority: Must · v2.2

- [ ] Test: returns rows, columns, labels and which seats are taken (holds count as taken)
- [ ] Test: 404 for deleted listings and suspended vendors
- [ ] Test: no buyer data in the response

## TB-55 · KAN-65 · Movies grouped by title, and an exact movie filter

- Branch: `feat/TB-55-movies-grouped-by-title`
- PR base: `v2`
- Category: Events · Priority: Must · v2.2

- [ ] Test: /api/movies groups shows by title with next show and lowest price; pagination counts movies
- [ ] Test: started, deleted and suspended shows are left out
- [ ] Test: movie= matches the exact title (not Dune: Part Two for Dune), with date

## TB-56 · KAN-66 · Clear error pop-ups and 403/404 pages

- Branch: `feat/TB-56-error-popups-and-pages`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: a 403 or 500 from the API opens a dialog with the big status code
- [ ] Test: 409, 422 and inline-handled errors don't pop up
- [ ] Test: a non-admin on /admin sees the 403 page; an unknown URL sees 404

## TB-57 · KAN-67 · App shell: category navigation, home tiles and themes

- Branch: `feat/TB-57-app-shell-and-themes`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: header has Movies, Trains, Buses, Flights and My bookings with aria-current
- [ ] Test: home shows four big tiles and nothing else
- [ ] Test: each section sets its own theme

## TB-58 · KAN-68 · Movies: now showing, movie page, date strip and showtimes

- Branch: `feat/TB-58-movies-pages`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: the grid shows one card per movie
- [ ] Test: the date strip filters the cinemas and showtimes
- [ ] Test: sold-out and filling-fast showtimes say so in words

## TB-59 · KAN-69 · Seat map, review and pay

- Branch: `feat/TB-59-seat-map-review-pay`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: pick how many seats, then select that many on the map
- [ ] Test: taken seats can't be selected; a 409 marks them and refreshes
- [ ] Test: review shows seats, total and the hold time, then pays

## TB-60 · KAN-70 · Trains, buses and flights: search and journey results

- Branch: `feat/TB-60-journey-search-and-results`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: From, To and date run the search; swap swaps
- [ ] Test: rows show departure, duration and arrival
- [ ] Test: the old events page's behaviours are ported and it is removed

## TB-61 · KAN-71 · Your ticket: confirmation page and bookings as tickets

- Branch: `feat/TB-61-tickets`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: after booking you land on the ticket with its seats
- [ ] Test: My bookings shows each booking as a ticket of its category
- [ ] Test: cancel and pay now still work

## TB-62 · KAN-72 · Frontend: Sell on Sanchara page

- Branch: `feat/TB-62-sell-on-sanchara-page`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: the application form is submitted
- [ ] Test: pending, verified and rejected-with-reason states render
- [ ] Test: admins don't see the link

## TB-63 · KAN-73 · Frontend: vendor dashboard

- Branch: `feat/TB-63-vendor-dashboard`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: category options are limited to the approved ones
- [ ] Test: creating a listing calls the vendor endpoint
- [ ] Test: sales totals render

## TB-64 · KAN-74 · Frontend: admin vendors tab

- Branch: `feat/TB-64-admin-vendors-tab`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [ ] Test: the pending queue verifies a vendor
- [ ] Test: reject asks for a reason
- [ ] Test: suspend and reinstate appear by status

## TB-65 · KAN-75 · README and screenshots for the redesign and vendors

- Branch: `docs/TB-65-redesign-readme`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.2

- [ ] README covers the per-category flows, seats, error pop-ups and vendors with screenshots
- [ ] Test report numbers match a real run

## TB-66 · KAN-76 · Fixes from the independent frontend review

- Branch: `fix/TB-66-review-fixes`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.2

- [x] Test: how-many buttons wait for the seat layout; trains and flights never show a map
- [x] Test: a sold-out or closed show says so instead of opening the flow
- [x] Test: cinema cards have an accessible name
- [x] Test: each booking step moves focus to its heading; the chosen count is `aria-pressed`
- [x] Test: the error dialog makes the page behind it inert
- [x] Test: logging in from /admin comes back to /admin
- [x] `docs/design.md` says `aisles_after`, matching the code

## TB-67 · KAN-77 · Design: auth v2.3

- Branch: `docs/TB-67-auth-v23-design`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.3

- [ ] design.md has the v2.3 auth section; emails are no longer out of scope
- [ ] tickets.md and CLAUDE.md list TB-67 to TB-74

## TB-68 · KAN-78 · 7-day sessions

- Branch: `feat/TB-68-seven-day-sessions`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.3

- [ ] Test: a login token expires 7 days after it was issued
- [ ] Test (frontend): a token with days left keeps you logged in

## TB-69 · KAN-79 · Email sender and daily cap

- Branch: `feat/TB-69-email-sender`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.3

- [ ] Test: console sender records the mail
- [ ] Test: SMTP sender logs in with STARTTLS, sends, and uses a 10 s timeout (fake smtplib)
- [ ] Test: the daily cap stops sending once reached, atomically
- [ ] Test: a failed send raises EmailSendFailed

## TB-70 · KAN-80 · Sign-up with an emailed code

- Branch: `feat/TB-70-otp-signup`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.3

- [ ] Test: register creates no user, stores a pending sign-up and sends a code; 202
- [ ] Test: register for an existing account sends an 'already have an account' mail; still 202
- [ ] Test: verify with the right code creates the user and returns a token
- [ ] Test: wrong, expired and dead codes; unknown email gets INVALID_CODE
- [ ] Test: 5 guesses per code, counted atomically under parallel requests
- [ ] Test: resend throttle 60 s and 5 a day, also for unknown emails
- [ ] Test: a send failure returns 503 EMAIL_SEND_FAILED
- [ ] Test: pending sign-ups can't log in
- [ ] Test fixtures create users directly, not through register

## TB-71 · KAN-81 · Verify-email page

- Branch: `feat/TB-71-verify-email-page`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.3

- [ ] Test: register goes to /verify-email with the email
- [ ] Test: the right code logs you in and goes home
- [ ] Test: a wrong code shows inline
- [ ] Test: resend counts down 60 s and respects retry_after

## TB-72 · KAN-82 · Google sign-in (backend)

- Branch: `feat/TB-72-google-signin`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.3

- [ ] Test: a new Google user is created with no password and gets a token
- [ ] Test: returning Google user found by google_sub
- [ ] Test: links an existing gmail.com or hd user; never an admin; otherwise 409
- [ ] Test: email_verified false or a bad token returns 401
- [ ] Test: no GOOGLE_CLIENT_ID returns 503
- [ ] Test: a Google-only user's password login is the generic 401
- [ ] Test: a pending sign-up for that email is removed

## TB-73 · KAN-83 · Continue with Google button

- Branch: `feat/TB-73-google-button`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.3

- [ ] Test: no button without VITE_GOOGLE_CLIENT_ID
- [ ] Test: the Google credential is exchanged for a token and you land home
- [ ] Test: a 409 explains that the account can't be linked

## TB-74 · KAN-84 · README: auth setup and test numbers

- Branch: `docs/TB-74-auth-readme`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.3

- [ ] README explains Gmail app password and Google OAuth client setup
- [ ] Test numbers match a real run

## TB-75 · KAN-85 · Design: v2.4

- Branch: `docs/TB-75-v24-design`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.4

- [ ] design.md has the v2.4 sections; tickets.md and CLAUDE.md list TB-75 to TB-81

## TB-76 · KAN-86 · Email the ticket once a booking is confirmed

- Branch: `feat/TB-76-confirmation-email`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.4

- [ ] Test: booking with payments off emails the ticket once, after the response
- [ ] Test: an idempotent replay sends no second email
- [ ] Test: payment verify emails once
- [ ] Test: a failed send releases the claim and the sweep retries it
- [ ] Test: a stale claim (over 10 min) is retried; a fresh one is not
- [ ] Test: pending, cancelled and expired bookings are never mailed
- [ ] Test: a failed send never fails the booking
- [ ] Test: sender logs mask the address and omit the body

## TB-77 · KAN-87 · Booked pop-up

- Branch: `feat/TB-77-booked-popup`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.4

- [ ] Test: a confirmed booking shows the category's 'booked' pop-up with its summary
- [ ] Test: View ticket is focused and closes the pop-up; Esc closes it
- [ ] Test: no pop-up while the booking waits for payment; it appears after paying

## TB-78 · KAN-88 · Upcoming and past bookings

- Branch: `feat/TB-78-bookings-when-filter`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.4

- [ ] Test: when=upcoming returns live pending and confirmed bookings of events not yet started
- [ ] Test: when=past returns cancelled, expired and started ones
- [ ] Test: totals are per filter; no filter keeps today's behaviour
- [ ] Test: an unknown value is 422

## TB-79 · KAN-89 · Tidy My bookings and the header

- Branch: `feat/TB-79-tidy-bookings-and-header`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.4

- [ ] Test: Upcoming and Past & cancelled tabs with counts, fetched with when=
- [ ] Test: a long seat list is shortened, full list in the accessible name
- [ ] Test: opening a row shows the ticket with Pay now and Cancel
- [ ] Test: the account menu holds Sell or Admin and Log out; the main nav keeps 5 links

## TB-80 · KAN-90 · Landing page

- Branch: `feat/TB-80-landing-page`
- PR base: `v2`
- Category: Frontend · Priority: Must · v2.4

- [ ] Test: a visitor at / sees the landing page with Get started and Log in
- [ ] Test: a logged-in user at / sees the category tiles
- [ ] Test: a category link while logged out goes to login and back after

## TB-81 · KAN-91 · README, screenshots and live run

- Branch: `docs/TB-81-v24-readme`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.4

- [ ] README covers v2.4 with screenshots from a live run
- [ ] Test numbers match a real run

## TB-82 · KAN-92 · Design: security hardening

- Branch: `docs/TB-82-security-design`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.5

- [ ] design.md has the v2.5 section; tickets.md and CLAUDE.md list TB-82 to TB-93

## TB-83 · KAN-93 · Sign-up can't be hijacked

- Branch: `fix/TB-83-signup-hijack`
- PR base: `v2`
- Category: Backend + Frontend · Priority: Must · v2.5

- [ ] Test: verify needs the pending sign-up's password; a re-register by someone else can't set the account's password
- [ ] Test: a wrong password counts as a guess
- [ ] Test (frontend): the verify page sends the password from Register, and asks for it after a refresh

## TB-84 · KAN-94 · Rate limits on login, verify and Google

- Branch: `feat/TB-84-auth-rate-limits`
- PR base: `v2`
- Category: Backend + Frontend · Priority: Must · v2.5

- [ ] Test: 10 failed logins per email in 15 min, then 429 with retry_after; a success doesn't count
- [ ] Test: 30 login attempts per IP in 15 min
- [ ] Test: verify-email and Google limited per IP
- [ ] Test: limits are atomic under parallel requests
- [ ] Test (frontend): a 429 on login shows inline with the wait

## TB-85 · KAN-95 · Sign-up spam limits and a reserved ticket allowance

- Branch: `feat/TB-85-signup-spam-limits`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: register and resend limited to 10 per IP per hour
- [ ] Test: sign-up codes can't use more than EMAIL_CODE_SHARE; ticket emails still go out

## TB-86 · KAN-96 · No line breaks in listings; one bad ticket email can't stop the rest

- Branch: `fix/TB-86-email-poison-pill`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: control characters in name, venue, origin, destination, operator are 422 (admin and vendor)
- [ ] Test: the ticket subject never contains a line break
- [ ] Test: an unexpected error on one ticket email releases it and the retry job carries on

## TB-87 · KAN-97 · Passwords over 72 bytes

- Branch: `fix/TB-87-long-passwords`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: register with more than 72 bytes is 422 on password, not 500
- [ ] Test: login with a very long password is the generic 401

## TB-88 · KAN-98 · Refuse weak secrets

- Branch: `fix/TB-88-weak-secrets`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: settings refuse a JWT_SECRET under 32 characters or the example value
- [ ] Test: sign-up codes use a derived key, not the JWT secret itself
- [ ] Test: seed_admin refuses a weak or example ADMIN_PASSWORD

## TB-89 · KAN-99 · Log out everywhere and security headers

- Branch: `feat/TB-89-logout-all-and-headers`
- PR base: `v2`
- Category: Backend + Frontend · Priority: Must · v2.5

- [ ] Test: logout-all makes older tokens 401; a new login works
- [ ] Test: security headers on API responses; no-store on auth
- [ ] Test: /docs only when EXPOSE_DOCS
- [ ] Test (frontend): Log out everywhere in the account menu

## TB-90 · KAN-100 · No seat hoarding

- Branch: `feat/TB-90-no-seat-hoarding`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: a 4th unpaid hold across shows is 409 TOO_MANY_HOLDS
- [ ] Test: Gmail dots and +tags map to one account at sign-up
- [ ] Test: migration backfills email_canonical and keeps it unique

## TB-91 · KAN-101 · Smaller fixes from the review

- Branch: `fix/TB-91-review-small-fixes`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: the same Idempotency-Key with a different body is 422 IDEMPOTENCY_KEY_REUSED
- [ ] Test: a bad X-Request-ID is replaced
- [ ] Test: someone else's booking is 404 on cancel and pay
- [ ] Test: two parallel requests for the same seats give one 201 and one 409

## TB-92 · KAN-102 · Google key fetch reuses one session

- Branch: `fix/TB-92-google-session`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: the verifier builds its transport once and reuses it

## TB-93 · KAN-103 · README: security section and test numbers

- Branch: `docs/TB-93-security-readme`
- PR base: `v2`
- Category: Docs · Priority: Must · v2.5

- [ ] README explains the hardening and what is still out of scope
- [ ] Test numbers match a real run

## TB-94 · KAN-104 · Fixes from the independent check of v2.5

- Branch: `fix/TB-94-independent-check-fixes`
- PR base: `v2`
- Category: Backend · Priority: Must · v2.5

- [ ] Test: 10 wrong logins from one IP can't lock the account for everyone else (failures keyed on email+IP; a high email-only ceiling)
- [ ] Test: Google sign-in and login find an account by its canonical Gmail address
- [ ] Test: register for an existing account still runs bcrypt
- [ ] Test: while a pending sign-up is live, registering again doesn't overwrite it or send another email
- [ ] Test: a parallel replay of the same Idempotency-Key returns the original booking even at the hold cap
- [ ] Test: EXPOSE_DOCS defaults to off
- [ ] Test: seed_admin refuses an ADMIN_PASSWORD over 72 bytes cleanly


## TB-95 · KAN-106 · Release v2 to main and deploy it on Vercel

- Branch: `chore/release-v2-google-signin`
- PR base: `main`
- Category: DevOps · Priority: Must · v2 release

- [ ] `main` contains v2; the Incubyte submission stays at `4a5f716` (tag `v1-submission`)
- [ ] Opening `/login` (or any route) directly loads the app, not a Vercel 404
- [ ] "Continue with Google" shows on the live login page and signs a user in
- [ ] The API reads hosted Postgres URLs and runs migrations at build time
- [ ] Backend, frontend and pr-rules checks are green
