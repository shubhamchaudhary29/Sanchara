# Sanchara

A ticket booking system for movies, trains, buses and flights: search, book, pay with Razorpay, and manage your bookings. Admins create and manage listings, and listings can be imported from TMDB, the Indian Railways timetable and Duffel. Built test-first for the Incubyte TDD kata.

**Live demo: https://sanchara-five.vercel.app/**

Log in as a user with `asha@sanchara.dev` / `asha12345`, or as an admin with `admin@sanchara.dev` / `admin12345`, or sign up with Google.

> **Two versions.** The tag `v1-submission` is the Incubyte submission: an event booking system. v2, built after submitting with the same ticket-by-ticket TDD process and now on `main`, adds the four categories, imported data, payments, vendors, seat maps, a category-first redesign, verified sign-up, Google sign-in and a landing page. This README describes v2; [what changed in v2](#v2-categories-imported-data-and-payments) is summarised below.

![The landing page visitors see first](docs/screenshots/41-landing.png)

The one thing I cared about most: **a booking is never wrong.** Ticketing breaks when lots of people go for the same few seats at once, the way IRCTC's Tatkal window does every morning. So the database itself guarantees there are no oversold seats, no double bookings when a request is retried, no seats handed back twice on cancel, and, since v2, no money taken without either a ticket or a refund. Each guarantee has a test that proves it.

## What it does

| Who | Can |
| --- | --- |
| Visitor | Sign up with an email code or with Google, and log in (a login lasts 7 days) |
| User | Browse movies, trains, buses and flights; search by name, route, travel date, venue and price; book and pay; see their bookings; cancel before departure (a paid booking is refunded in full) |
| Vendor | A cinema, bus operator or travel desk that applied and was verified: list its own shows and trips, see its sales |
| Admin | Everything a user can, plus create, edit and delete listings (with routes for trains, buses and flights), add seats, and verify, reject, suspend or reinstate vendors |

## Tech stack

| Part | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| Database | PostgreSQL 16 |
| Auth | JWT (HS256, 60 minutes), bcrypt |
| Payments | Razorpay (test mode), over its REST API with `httpx` |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query |
| Tests | pytest on real Postgres, Vitest and React Testing Library |
| Tooling | Docker Compose, GitHub Actions, ruff, oxlint |

Why these, and what I turned down, is in the [decision records](docs/adr).

## Architecture

```mermaid
flowchart LR
    B[React SPA<br/>Vite · Tailwind · TanStack Query] -- "HTTPS + JWT" --> R
    subgraph API["FastAPI (stateless, any number of copies)"]
        R[Router<br/>HTTP, auth guards, validation] --> S[Service<br/>all business rules]
        S --> P[Repository<br/>all SQL]
    end
    P -- "atomic UPDATE ... RETURNING" --> D[(PostgreSQL<br/>constraints · row locks)]
```

The backend is a modular monolith split by feature (`auth`, `events`, `bookings`). Each feature has a router (HTTP only), a service (every business rule, no FastAPI or SQL) and a repository (all SQL). Services depend on repository Protocols, so they're unit-tested with fakes as well as end to end. Tokens are stateless, so the API scales out by adding copies.

### How a booking stays correct

```sql
UPDATE events
SET seats_available = seats_available - :n
WHERE id = :id AND deleted_at IS NULL AND starts_at > now() AND seats_available >= :n
RETURNING ticket_price;
```

- **No overselling.** Seats are checked and taken in one statement. Postgres row-locks the event, so buyers queue up and each sees what the previous one left. My first version read the seats, checked them in Python, then wrote; under a 50-thread test it sold **50 tickets for 10 seats**. The single UPDATE sells exactly 10, every run ([ADR 2](docs/adr/0002-atomic-seat-reservation.md)).
- **Safe retries.** An optional `Idempotency-Key` header plus `UNIQUE (user_id, idempotency_key)` means a retried request returns the original booking instead of a second one ([ADR 3](docs/adr/0003-idempotent-bookings.md)).
- **Cancel exactly once.** The status check is part of the cancel UPDATE, so five simultaneous cancels return the seats once.
- **Prices don't move.** The ticket price is copied onto the booking, so later price changes never alter what someone paid.
- **A safety net underneath.** `CHECK (seats_available >= 0)`, unique event codes, valid categories and statuses are all database constraints.

## Running it locally

You need Docker, Python 3.12+ and Node 22.

```bash
git clone https://github.com/shubhamchaudhary29/Sanchara.git
cd Sanchara

# 1. Database (Postgres 16 on localhost:5432, with a separate test database)
make db

# 2. Backend
cp .env.example backend/.env       # set JWT_SECRET to a long random string
python -m venv backend/.venv && source backend/.venv/bin/activate
make install
make migrate
make seed                          # optional: demo events, an admin and a user
make run                           # API on http://localhost:8000 (docs at /docs when EXPOSE_DOCS=true)

# 3. Frontend (in a second terminal)
make web                           # app on http://localhost:5173
```

`make seed` needs an empty database. If you ran v1 before, drop the database and migrate again: the v2 categories migration refuses to turn concerts into movies.

### Payments (optional)

Out of the box `PAYMENTS_PROVIDER=none`, and bookings confirm at once as in v1. To take payments:

1. Create a free Razorpay account, switch the dashboard to **Test mode**, generate test API keys, and make sure payments are captured automatically.
2. In `backend/.env` set `PAYMENTS_PROVIDER=razorpay`, `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`.
3. Run `make sweep` every minute or so (a cron job, or `watch -n 60 make sweep`). It confirms payments nobody verified, expires unpaid holds and retries refunds.

Razorpay's test cards and UPI ids work in Checkout; no real money moves.

### Sign-up emails and Google sign-in (optional)

Sign-up sends a 6-digit code by email. Out of the box `EMAIL_PROVIDER=console`, which prints each email in the API's terminal, so you can copy the code from there. To send real emails through Gmail:

1. Turn on 2-Step Verification for your Google account. Then create an app password at <https://myaccount.google.com/apppasswords>.
2. In `backend/.env` set:
   - `EMAIL_PROVIDER=smtp`
   - `SMTP_USER=you@gmail.com`
   - `SMTP_PASSWORD=<the 16-character app password>`
   - optionally `EMAIL_FROM="Sanchara <you@gmail.com>"`

   Gmail allows about 500 emails a day. The app stops at `EMAIL_DAILY_CAP` (400 by default), so nobody can use the quota up.

For "Continue with Google":

1. In Google Cloud Console, go to **APIs & Services → Credentials → Create credentials → OAuth client ID**.
2. Choose **Web application** and add `http://localhost:5173` as an authorized JavaScript origin.
3. Put the client id in `backend/.env` as `GOOGLE_CLIENT_ID`, and in `frontend/.env` as `VITE_GOOGLE_CLIENT_ID`. Without it, the button stays hidden.

### Importing listings (optional)

```bash
make import SOURCE=bus_sample      # no setup needed
make import SOURCE=tmdb            # needs TMDB_API_KEY (free, themoviedb.org > Settings > API)
make import SOURCE=trains_csv      # needs TRAINS_CSV: the Indian Railways time table CSV from data.gov.in
make import SOURCE=duffel          # needs DUFFEL_TOKEN: a duffel_test_ token from app.duffel.com
```

Re-running an import is safe: it updates what changed and never touches listings people have booked.

Demo accounts created by `make seed`:

| Role | Email | Password |
| --- | --- | --- |
| Admin | admin@sanchara.dev | admin12345 |
| User | asha@sanchara.dev | asha12345 |

Without the demo data, create the first admin with `python -m app.seed_admin` (it reads `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `ADMIN_NAME`). Registration always creates normal users.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/sanchara` | App database |
| `TEST_DATABASE_URL` | `.../sanchara_test` | Used by the test suite |
| `JWT_SECRET` | none (required) | Signs access tokens; the app won't start without it |
| `JWT_TTL_MINUTES` | `60` | Token lifetime |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated origins allowed to call the API |
| `VITE_API_URL` | `http://localhost:8000` | Frontend: where the API lives |
| `PAYMENTS_PROVIDER` | `none` | `none` (confirm at once) or `razorpay` |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | none | Razorpay test-mode keys |
| `TMDB_API_KEY`, `TRAINS_CSV`, `TRAINS_LIMIT`, `DUFFEL_TOKEN` | none, none, `200`, none | One per import source |

## Tests

```bash
make test        # backend: 436 tests on real Postgres, 96% coverage
make web-test    # frontend: lint, strict type check and build, 109 tests
```

The full results, per-file test lists and coverage table are in the **[test report](docs/test-report.md)**. The concurrency tests (overselling, bulk buyers, parallel idempotent requests, parallel cancels, and in v2 two sweepers at once and a payment racing the sweeper) run real overlapping transactions with no rollback fixture.

CI runs on every pull request, and `main` is protected so nothing merges unless all three checks pass:

- **backend:** ruff lint and format, migrations up/down/up, the pytest suite with a 90% coverage floor
- **frontend:** oxlint, `tsc` and Vite build, Vitest
- **pr-rules:** PR title `KAN-m [TB-n] …`, a Jira link in the description, and every commit following `<type>(TB-n): …`

## API

All endpoints except the sign-up and login ones and health need `Authorization: Bearer <token>`. Every error has the same shape: `{"error": {"code", "message", "details", "request_id"}}`.

| Method and path | Who | What it does |
| --- | --- | --- |
| `POST /api/auth/register` | anyone | Start a sign-up: emails a 6-digit code; no account exists yet (always 202) |
| `POST /api/auth/verify-email` | anyone | Right code: create the account (always a normal user) and get a token |
| `POST /api/auth/resend-code` | anyone | New code, at most one a minute and 5 a day per address |
| `POST /api/auth/google` | anyone | Sign in or up with a Google ID token |
| `POST /api/auth/login` | anyone | Get a token, valid for 7 days |
| `GET /api/events` | user | Upcoming events, soonest first, with `can_book` |
| `GET /api/events/search` | user | Filter by `q`, `venue`, `category`, `origin`, `destination`, `date`, `from`, `to`, `min_price`, `max_price` |
| `POST /api/events` | admin | Create an event |
| `PUT /api/events/{id}` | admin | Edit an event (not its seats) |
| `DELETE /api/events/{id}` | admin | Soft delete; refused while confirmed or unpaid bookings exist |
| `POST /api/events/{id}/add-seats` | admin | Release more seats |
| `POST /api/events/{id}/book` | user | Book 1 to 10 tickets; optional `Idempotency-Key` header. With payments on, holds the seats and returns a Razorpay order |
| `POST /api/bookings/{id}/payment/verify` | the booker | Confirm a hold with Checkout's signed result (a late payment is refunded) |
| `GET /api/bookings/me` | user | My bookings, newest first, with `can_cancel`, the order to resume an unpaid one, and any refund; `?when=upcoming` or `?when=past` splits them |
| `POST /api/bookings/{id}/cancel` | the booker | Cancel before departure, once; a paid booking is refunded in full |
| `GET /api/health` | anyone | Liveness and database check |

Interactive docs are at `/docs` when the API runs with `EXPOSE_DOCS=true` (`.env.example` sets it; it's off by default). Every status code, error code and edge-case decision is in **[docs/design.md](docs/design.md)**.

## v2: categories, imported data and payments

I built v2 after submitting v1, on its own branch, with the same process: a plan first, a critique round, then 17 Jira tickets (TB-25 to TB-41), each a red-green PR with CI.

**The plan, and what the critique changed.** I asked for payment gateways, trains, buses, flights and movies, and data fetched from somewhere. Claude wrote a draft plan. Two agents attacked it, one on architecture and scope and one on payments and races, and a third defended it and settled the arguments. They caught real problems before any code was written:

- `bookings.status` was `String(10)`, and `pending_payment` is 15 characters.
- Calling Razorpay while the event row is locked would make every buyer wait on a network call.
- A Razorpay order never expires, so a payment can arrive after the hold has run out.

They also cut things: webhooks (no public URL when running locally) and an admin "Import" button.

**Payments** ([ADR 6](docs/adr/0006-payment-state-machine.md)). Booking holds the seats for 10 minutes and commits before Razorpay is called. Checkout's signed result confirms the hold with one guarded `UPDATE`. A payment that can't confirm its booking gets a refund row in the same transaction. Cancelling a paid booking refunds it in full. `make sweep` confirms payments nobody verified, expires holds and retries refunds.

**Hardening.** After the 17 tickets, an independent agent that hadn't seen the code reviewed the payments flow. It found no way to lose money, oversell or refund twice. It did find six gaps, and TB-42 fixed them test-first:

- A user's own expired hold blocked them from booking again.
- A refund Razorpay marked "failed" was counted as done.
- Late payments were only checked for 24 hours.
- A retry could release another request's hold.
- Verify trusted an uncaptured payment.
- A non-ASCII signature caused a 500.

Known limit: money that reaches an expired order more than 7 days after booking is only caught by a webhook, which this local setup doesn't have.

**Imported listings** ([ADR 7](docs/adr/0007-import-upsert.md)). Most of the data is real, but some fields had to be generated. This is exactly which:

| Category | Source | Real | Generated |
| --- | --- | --- | --- |
| Movies | TMDB `now_playing`, region India | Title, TMDB id | Cinema, showtimes (next 3 days), price, seats |
| Trains | Indian Railways time table CSV, data.gov.in | Train number and name, stations, departure and arrival times, distance | Dates (the file has no running days, so every train is listed daily for a week), price (from distance), seats |
| Flights | Duffel test mode | Airports, times, flight numbers | Price in rupees, seats. The airline is Duffel Airways, Duffel's fictional test airline, and is labelled so |
| Buses | A sample routes file in this repo | City names | Everything else; there is no free public bus API for India |

Amadeus closed its free flight API in July 2026, which is why flights come from Duffel. TMDB's terms require a credit, which is in the footer. This workspace couldn't reach TMDB, Duffel or the data.gov.in download, so the importers are tested against fixtures written in each API's response shape. The first run with real keys is worth watching.

| | |
| --- | --- |
| ![All categories](docs/screenshots/10-all-categories.png) | ![Buses](docs/screenshots/12-buses.png) |
| Category tabs | Trips show the route with departure and arrival |
| ![My bookings with payments](docs/screenshots/13-my-bookings-payments.png) | ![Admin route fields](docs/screenshots/14-admin-route-fields.png) |
| Awaiting payment with Pay now, expired, refunded | Route fields appear for trains, buses and flights |

## v2.1 and v2.2: vendors, seats and one section per category

After v2 I asked for three more things: a vendor system, every category to feel like its own product, and clear messages when someone goes where they shouldn't. Same process: a plan, an agent critique, Jira tickets TB-43 to TB-65, and one red-green PR per ticket.

**Vendors.** A business applies from **Sell on Sanchara**, and an admin verifies or rejects it with a reason. A verified vendor lists its own shows and trips, limited to the categories it was approved for, and sees its sales: totals per listing, never who bought. Vendor status is read from the database on every request, not from the token, so a suspension takes effect at once. A suspended vendor's listings disappear from search and can't be booked, because that check is part of the seat `UPDATE` itself. Someone else's listing returns 404, not 403, so ids can't be probed.

**Seats.** Every listing has a seat layout from its category: movies are rows A, B, C… with an aisle down the middle, buses run 2 + 1, trains have 8-berth bays, and flights run A to F. Movies and buses let you pick seats on a map. Trains and flights assign the lowest free seats, the way IRCTC and airlines do at booking. A taken seat is a primary key violation on `booking_seats (event_id, seat_label)`, so two people can't get the same seat. The loser gets a 409 naming the seat, and the map refreshes. Seats come back the moment a booking is cancelled or a hold expires.

**One section per category.** Home is just four tiles. Each category has its own page, colours and flow:

- **Movies** work like BookMyShow: now showing → the movie's page with a date strip and showtimes ("Filling fast" and "Sold out" are written out) → how many seats → seat map → review with "Seats held till …" → pay → ticket.
- **Trains, buses and flights** open on a big From ⇄ To and date search. Results read departure → duration → arrival, with "+1 day" when you arrive the next day.

Every booking ends on a ticket for its category (movie ticket, train ticket with berths, bus ticket, boarding pass), and My bookings shows the same tickets.

**Errors you can see.** A 403, a server error or a dropped connection opens one clear pop-up: the big status code, a plain sentence, and the request id to quote. Going to the admin panel as a normal user shows a full **403 · Forbidden** page, and an unknown address shows **404**. A taken seat or a bad form field stays inline, next to the thing you need to fix.

| | |
| --- | --- |
| ![Now showing](docs/screenshots/21-now-showing.png) | ![Movie page](docs/screenshots/22-movie-page.png) |
| Now showing | Date strip and showtimes |
| ![Seat map](docs/screenshots/24-seat-map.png) | ![Ticket](docs/screenshots/25-ticket.png) |
| Pick your seats; taken ones are struck through | You land on the ticket |
| ![Trains](docs/screenshots/26-trains.png) | ![Flights](docs/screenshots/27-flights.png) |
| Trains: departure, duration, arrival | Flights get their own colours |
| ![Bus seats](docs/screenshots/29-bus-seats.png) | ![My bookings](docs/screenshots/30-my-bookings.png) |
| Bus seat map, 2 + 1 | My bookings as tickets |
| ![403 pop-up](docs/screenshots/33-forbidden-popup.png) | ![403 page](docs/screenshots/31-forbidden-page.png) |
| An admin trying to sign up as a vendor: the server says no, the pop-up says why | A normal user opening /admin |
| ![Admin vendors](docs/screenshots/34-admin-vendors.png) | ![Vendor dashboard](docs/screenshots/36-vendor-dashboard.png) |
| Admin: the vendor queue | A vendor's sales and listings |
| ![Rejected application](docs/screenshots/37-sell-rejected.png) | ![Phone](docs/screenshots/38-mobile-home.png) |
| A rejected vendor sees the reason and can apply again | On a phone the sections move to a bottom tab bar |

The screenshots come from a real run: the API on a fresh Postgres, the demo seed plus shows and vendors created through the API, and Chrome driven by Playwright. That run turned up four bugs the unit tests couldn't see: the phone tab bar was stuck under the header (a `backdrop-filter` makes `position: fixed` relative to the header), the movie section's dark background stopped at the content column, white text on the light movie accent was hard to read, and overnight trains looked like they arrived before they left. All four were fixed in TB-65.

## v2.3: real emails only, and a 7-day login

Only people who control a real inbox can get an account. There are two ways in:

- **Email and password.** Sign-up emails a 6-digit code, and **no account exists until the right code comes back.** Creating the user only after verification was the main catch of the design critique. If unverified accounts existed, someone could register your Gmail address with their own password and wait. When you later signed in with Google, their password would become live on your account.
- **Continue with Google.** Google has already verified the email. An existing account with the same address is linked only when Google owns that address (Gmail or Google Workspace), and never when it's an admin account.

![Check your email](docs/screenshots/40-verify-email.png)

The details that keep codes safe:

- **Guessing is capped.** 5 guesses per code, counted with one conditional `UPDATE`, so parallel requests can't sneak extra tries. A code expires after 10 minutes.
- **Sending is capped.** At most 5 codes a day per address, at least a minute apart. Codes are stored as an HMAC and compared in constant time.
- **No leaks.** Sign-up and resend never reveal whether an address has an account. If it does, its owner gets an "already have an account" email instead of a code.
- **Gmail's quota is protected.** A shared daily cap is counted atomically, and the mail is sent only after the database commit.

A login now lasts 7 days. The honest trade-off: there are no refresh tokens and no server-side revocation, so logging out clears the token in that browser only.

## v2.4: a front door, a "you're booked" moment, and a tidier My bookings

- **Landing page.** Visitors now see what Sanchara is before anything asks them to log in. If you open a section such as `/flights` while logged out, you log in and come straight back to it. Once you're logged in, `/` shows the four category tiles.
- **Booked pop-up.** A confirmed booking now shows "Yay! Your flight is booked" (or train, bus, or show) with the seats, total and reference, and offers **View ticket** and **My bookings**. A booking waiting on payment gets no pop-up until it's paid.
- **Ticket by email.** The ticket also goes to your inbox, through the same Gmail sender as sign-up codes. It's free, and capped daily like the codes. Each booking is mailed at least once and never twice: a sender claims the booking with a 10-minute lease and stamps it sent, and the sweep retries any email that failed. A failed email never fails the booking.
- **My bookings.** The page used to stack every full ticket on top of the next. Now it has **Upcoming** and **Past & cancelled** tabs with counts (filtered by the server, `when=`), and each booking is one compact row: date, name, seats, status and price. **View ticket** opens the full ticket with Pay now and Cancel. Long seat lists are shortened, but screen readers still get the full list. Sell, Admin and Log out moved into an account menu, so the header keeps just the five main links.

| | |
| --- | --- |
| ![Booked pop-up](docs/screenshots/43-booked-popup.png) | ![My bookings](docs/screenshots/44-my-bookings.png) |
| Yay, booked | My bookings: one row per booking |
| ![Ticket opened](docs/screenshots/45-my-bookings-open.png) | ![Phone](docs/screenshots/47-my-bookings-mobile.png) |
| View ticket opens the full ticket | On a phone |

**Bug found in the live run.** The first booked flight in the live run sent no email, even though every email test passed. FastAPI runs background tasks *before* the request's database session commits. So the email task, which opens its own session, couldn't see the new booking yet and quietly did nothing. The unit tests share one rolled-back session, so they could never see the gap. A new test with real commits reproduced it (`[None] != ['confirmed']`). The fix is to commit before scheduling the email, and the next live booking was mailed.

## v2.5: a security pass over the whole repository

I asked for a review of the whole repository that looked for security and architecture faults, then fixed every finding test-first (TB-82 to TB-92, then TB-94). The ones that mattered most:

- **Sign-up hijack.** An attacker could re-register your address with their own password while you were verifying, and your code would then create the account with *their* password. Now verifying needs the password as well as the code.
- **No limit on login attempts.** Login now allows 10 failures per email from one IP, 100 per email from anywhere, and 30 attempts per IP per 15 minutes, and verify-email and Google sign-in are limited per IP. Hits are counted atomically *before* the password is checked, so parallel guesses can't slip past.
- **One listing could stop every ticket email.** A line break in a listing name made the email subject raise an error that blocked the retry loop. Listing text now refuses control characters, the subject is forced onto one line, and one failing email can't stop the rest.
- **Sign-up spam could switch sign-up off for the day.** Sign-up is now limited per IP, and sign-up codes may use only part of the daily email cap, so ticket emails always go out.
- **Long passwords crashed sign-up.** Anything over 72 bytes (bcrypt's limit) is now a clear 422 instead of a 500.
- **Weak secrets were accepted.** The API refuses a short or example `JWT_SECRET`, sign-up codes use their own derived key, and `seed_admin` refuses a weak admin password.
- **A 7-day token couldn't be cancelled.** **Log out everywhere** (account menu) now ends every session on every device. API responses carry `nosniff`, `DENY` and `no-referrer` headers, auth responses aren't cached, and `/docs` is off unless `EXPOSE_DOCS=true`.
- **Seat hoarding.** One person can hold at most 3 unpaid bookings across all shows, and Gmail dots, `+tags` and googlemail.com count as one inbox, so one person can't open several accounts with aliases.
- **Smaller fixes:**
  - An Idempotency-Key reused for a different booking is refused.
  - `X-Request-ID` is checked before being echoed.
  - Someone else's booking is a 404, the same as a missing one.
  - Google's keys are fetched over one reused session.
  - A test now fires two parallel bookings for the same seats and checks that exactly one wins.

**Checking the fixes.** A second agent, one that hadn't written the fixes, then tried to break them. It found two bugs my own fixes had added, and both are fixed in TB-94:
- the per-email login limit let anyone lock the real owner out, so failures are now counted per email *and* IP, with a high email-only ceiling
- the Gmail alias rule broke Google sign-in for accounts saved with dots

TB-94 also fixed three more of its findings:
- register now takes the same time whether the account exists or not
- re-registering can no longer overwrite someone's sign-up while their code is live
- a replayed booking at the 3-hold cap returns the original booking

**What's checked and what isn't.** Every fix has tests, and a live check against a running API confirmed the main ones: the security headers, a 422 for a long password and for a listing name with a line break, a 401 for an old token after "log out everywhere", 429 on the 11th failed login, and `/docs` served only when exposed. Still not done: a Content-Security-Policy and frame headers, which belong on whatever serves the built frontend in production; security headers on unhandled 500s; trusting a proxy's client-IP header, needed before running behind one; plus-address aliases outside Gmail; and CAPTCHA for public sign-up.

## How it was built

- **Planning first.** A design doc covering what to build, why, and each technology choice, written before any code. Two AI agents then debated the plan (one attacking it, one defending it), and the plan was cut from 36 tickets to 24 based on what survived. The design write-up is in [Notion](https://app.notion.com/p/433426c3474181d180c3eb139b14618b), and the in-repo version is [docs/design.md](docs/design.md).
- **24 tickets, one pull request each**, tracked on a [Jira board](https://shubhammchaudharyyy.atlassian.net/jira/software/projects/KAN/boards) with epics for Foundation, Database, Auth, Backend API, Data Integrity, Frontend and Docs. The ticket list with acceptance criteria is in [docs/tickets.md](docs/tickets.md).
- **Red, then green, on every ticket.** Every feature PR starts with a `test(TB-n)` commit that fails, followed by a `feat(TB-n)` commit that makes it pass. PRs are merged with merge commits, never squashed, so the history in `git log` shows it. Each PR description links its Jira issue and quotes the red test output.
- **Refactor as its own pass.** While building the tickets I mostly went straight from green to the next ticket, so the refactor step was thin. Once everything was done I did a separate refactor pass (TB-25), with the full test suite as the safety net: shared the clock and page-size cap between services, replaced the repeated booking-status strings with a `BookingStatus` enum, pulled the search range checks into their own method, and built event pages in one place. Each refactor is its own `refactor(TB-n)` commit, and all 108 tests stayed green after every one.

## Screenshots (v1)

| | |
| --- | --- |
| ![Login](docs/screenshots/01-login.png) | ![Filtered by category](docs/screenshots/03-events-filtered.png) |
| Log in | Search and filters, kept in the URL |
| ![Booking dialog](docs/screenshots/04-booking-dialog.png) | ![Booking confirmed](docs/screenshots/05-booking-confirmed.png) |
| Ticket stepper with a live total | Booked |
| ![My bookings](docs/screenshots/06-my-bookings.png) | ![Admin](docs/screenshots/07-admin.png) |
| My bookings, cancel where allowed | Admin: edit, delete, add seats |
| ![Admin form validation](docs/screenshots/08-admin-validation.png) | ![Mobile](docs/screenshots/09-mobile-events.png) |
| The admin form checks input before sending | Works on a phone |

## My AI Usage

**Tools.** Claude (Anthropic), used through the Claude app as an agent connected to GitHub, Jira and Notion, with a cloud workspace where it ran the code, the tests and a headless browser. I tried Claude Code in the terminal first, then moved to the Claude app so the planning, the tickets and the code stayed in one conversation.

**How I used it.**

- **Planning.** I asked Claude to treat this like a real company project: plan before coding, and justify every choice (language, framework, database) in a design doc. I set the direction, using IRCTC-style reliability as inspiration, keeping the feature set small and focusing on not failing. I then had two Claude agents debate the plan, one criticising and one defending. That debate is why Redis, load testing and deployment were cut, why the edge cases (admin seeding, soft delete, 403 vs 404, `can_book` from the server) were decided up front, and why the schedule was rebuilt around my exams.
- **Tickets and workflow.** Claude broke the plan into 24 Jira issues under category epics and wrote the same plan into Notion and `docs/`. It also set up the repo workflow: `CLAUDE.md`, PR and commit templates, CI, and branch protection on `main`.
- **Code.** For every ticket Claude wrote the failing tests first, ran them to confirm the failure, committed them, then wrote the implementation and opened the PR with the Jira link. Every AI-assisted commit has a `Co-authored-by: Claude` trailer.
- **Checking its own work.** Claude ran the concurrency tests repeatedly to make sure they weren't flaky, fixed CI failures it caused (a lint rule that behaved differently in CI), and took the screenshots in a real browser. That last step caught a real bug: the booking dialog was clipped inside its card because of a CSS transform, and it was fixed in TB-24.

**Reflection.** The biggest gain was speed on everything around the code: the plan, the tickets, the CI rules and the PR descriptions all took minutes instead of hours, which left the time for the parts that matter. The most useful thing AI did wasn't writing code. It was the red step of TB-14, where a test showed the "obvious" booking code selling 50 tickets for 10 seats. I'd have been far less sure of the fix without seeing that failure first. The agent debate was also worth it: the critic found real gaps that I'd have hit on Sunday night. The risk is that it's easy to accept code you haven't read, so I made the red failures, the decision records and the PR descriptions the things I check, and they're also what I'd want to talk through in an interview.

**v2.** The same setup built v2 in one long session: a plan, three agents critiquing it, 17 Jira tickets, and every ticket worked red-green with its own PR and CI. Claude also ran the app against a real Postgres and took the v2 screenshots. The live run checked the failure path end to end: with Razorpay unreachable, booking answered `PAYMENT_UNAVAILABLE` and the seats went straight back on sale.

The raw, unedited chat history is in [`prompts/`](prompts).

## Project layout

```
backend/
  app/
    auth/        register, login, guards
    events/      CRUD, search (route and date too), add seats, soft delete
    bookings/    book, idempotency, holds, my bookings, cancel
    payments/    Razorpay adapter, signatures, checkout, verify, refunds, sweep
    imports/     TMDB, trains CSV, Duffel and bus sample sources; the upsert
    core/        settings, db session, errors, tokens, security
  migrations/    hand-written Alembic migrations (constraints live here)
  tests/         pytest, including the concurrency tests
frontend/
  src/
    api/         one API client and typed endpoint helpers
    auth/        token handling and auth context
    components/  event cards, booking dialog, filters, forms, guards
    pages/       events, my bookings, admin, login, register
docs/
  design.md      endpoints, error codes, data model, decisions
  tickets.md     every ticket (TB-1 to TB-41) and its acceptance criteria
  adr/           decision records
  test-report.md test results and coverage
  screenshots/
prompts/         raw AI chat history
```

## License

MIT
