# Sanchara

An event ticket booking system: browse upcoming concerts, conferences, matches and plays, book tickets, and manage your bookings. Admins create and manage events. Built test-first for the Incubyte TDD kata.

**Live demo: https://sanchara-five.vercel.app/**

Log in as a user with `asha@sanchara.dev` / `asha12345`, or as an admin with `admin@sanchara.dev` / `admin12345`.

![Upcoming events](docs/screenshots/02-events.png)

The one thing I cared about most: **a booking is never wrong.** Ticketing breaks when lots of people go for the same few seats at once, the way IRCTC's Tatkal window does every morning. So the database itself guarantees there are no oversold seats, no double bookings when a request is retried, and no seats handed back twice on cancel, and each guarantee has a test that proves it.

## What it does

| Who | Can |
| --- | --- |
| Visitor | Register and log in |
| User | Browse upcoming events, search by name, venue, category, dates and price, book tickets, see their bookings, cancel a booking before the event starts |
| Admin | Everything a user can, plus create, edit and delete events and add seats |

## Tech stack

| Part | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| Database | PostgreSQL 16 |
| Auth | JWT (HS256, 60 minutes), bcrypt |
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
make run                           # API on http://localhost:8000, docs at http://localhost:8000/docs

# 3. Frontend (in a second terminal)
make web                           # app on http://localhost:5173
```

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

## Tests

```bash
make test        # backend: 108 tests on real Postgres, 96.8% coverage
make web-test    # frontend: lint, strict type check and build, 39 tests
```

The full results, per-file test lists and coverage table are in the **[test report](docs/test-report.md)**. The four concurrency tests (overselling, bulk buyers, parallel idempotent requests, parallel cancels) run real overlapping transactions with no rollback fixture.

CI runs on every pull request, and `main` is protected so nothing merges unless all three checks pass:

- **backend:** ruff lint and format, migrations up/down/up, the pytest suite with a 90% coverage floor
- **frontend:** oxlint, `tsc` and Vite build, Vitest
- **pr-rules:** PR title `KAN-m [TB-n] …`, a Jira link in the description, and every commit following `<type>(TB-n): …`

## API

All endpoints except register, login and health need `Authorization: Bearer <token>`. Every error has the same shape: `{"error": {"code", "message", "details", "request_id"}}`.

| Method and path | Who | What it does |
| --- | --- | --- |
| `POST /api/auth/register` | anyone | Create an account (always a normal user) |
| `POST /api/auth/login` | anyone | Get a token |
| `GET /api/events` | user | Upcoming events, soonest first, with `can_book` |
| `GET /api/events/search` | user | Filter by `q`, `venue`, `category`, `from`, `to`, `min_price`, `max_price` |
| `POST /api/events` | admin | Create an event |
| `PUT /api/events/{id}` | admin | Edit an event (not its seats) |
| `DELETE /api/events/{id}` | admin | Soft delete; refused while confirmed bookings exist |
| `POST /api/events/{id}/add-seats` | admin | Release more seats |
| `POST /api/events/{id}/book` | user | Book tickets; optional `Idempotency-Key` header |
| `GET /api/bookings/me` | user | My bookings, newest first, with `can_cancel` |
| `POST /api/bookings/{id}/cancel` | the booker | Cancel before the event starts, once |
| `GET /api/health` | anyone | Liveness and database check |

Interactive docs are at `/docs` when the API is running. Every status code, error code and edge-case decision is in **[docs/design.md](docs/design.md)**.

## How it was built

- **Planning first.** A design doc covering what to build, why, and each technology choice, written before any code. Two AI agents then debated the plan (one attacking it, one defending it), and the plan was cut from 36 tickets to 24 based on what survived. The design write-up is in [Notion](https://app.notion.com/p/433426c3474181d180c3eb139b14618b), and the in-repo version is [docs/design.md](docs/design.md).
- **24 tickets, one pull request each**, tracked on a [Jira board](https://shubhammchaudharyyy.atlassian.net/jira/software/projects/KAN/boards) with epics for Foundation, Database, Auth, Backend API, Data Integrity, Frontend and Docs. The ticket list with acceptance criteria is in [docs/tickets.md](docs/tickets.md).
- **Red, then green, on every ticket.** Every feature PR starts with a `test(TB-n)` commit that fails, followed by a `feat(TB-n)` commit that makes it pass. PRs are merged with merge commits, never squashed, so the history in `git log` shows it. Each PR description links its Jira issue and quotes the red test output.
- **Refactor as its own pass.** While building the tickets I mostly went straight from green to the next ticket, so the refactor step was thin. Once everything was done I did a separate refactor pass (TB-25), with the full test suite as the safety net: shared the clock and page-size cap between services, replaced the repeated booking-status strings with a `BookingStatus` enum, pulled the search range checks into their own method, and built event pages in one place. Each refactor is its own `refactor(TB-n)` commit, and all 108 tests stayed green after every one.

## Screenshots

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

The raw, unedited chat history is in [`prompts/`](prompts).

## Project layout

```
backend/
  app/
    auth/        register, login, guards
    events/      CRUD, search, add seats, soft delete
    bookings/    book, idempotency, my bookings, cancel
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
  tickets.md     the 24 tickets and their acceptance criteria
  adr/           decision records
  test-report.md test results and coverage
  screenshots/
prompts/         raw AI chat history
```

## License

MIT
