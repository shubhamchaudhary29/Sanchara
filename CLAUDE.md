# Sanchara: working rules for Claude Code

Sanchara is an event ticket booking system built for the Incubyte TDD kata.
FastAPI + PostgreSQL backend in `backend/`, React + Tailwind frontend in `frontend/`.

- Design doc (Notion): https://app.notion.com/p/433426c3474181d180c3eb139b14618b
- Jira board: https://shubhammchaudharyyy.atlassian.net/jira/software/projects/KAN/boards

The design doc is the source of truth for endpoints, status codes, error codes and edge-case decisions.
If a ticket and the design doc disagree, stop and ask.

## Ticket keys

Every ticket has a plan key (TB-n) and a Jira key (KAN-m), where m = n + 10.

| Plan | Jira | Ticket |
| --- | --- | --- |
| TB-1 | KAN-11 | Project setup |
| TB-2 | KAN-12 | One error format |
| TB-3 | KAN-13 | User model and admin seed |
| TB-4 | KAN-14 | Register |
| TB-5 | KAN-15 | Login with JWT |
| TB-6 | KAN-16 | Auth guards |
| TB-7 | KAN-17 | Event model |
| TB-8 | KAN-18 | Create event |
| TB-9 | KAN-19 | List upcoming events |
| TB-10 | KAN-20 | Update event |
| TB-11 | KAN-21 | Search events |
| TB-12 | KAN-22 | Booking model |
| TB-13 | KAN-23 | Book tickets: rules |
| TB-14 | KAN-24 | Atomic seat reservation |
| TB-15 | KAN-25 | Optional Idempotency-Key |
| TB-16 | KAN-26 | Add seats |
| TB-17 | KAN-27 | My bookings |
| TB-18 | KAN-28 | Cancel booking |
| TB-19 | KAN-29 | Delete event (soft delete) |
| TB-20 | KAN-30 | Frontend setup and auth pages |
| TB-21 | KAN-31 | Events page |
| TB-22 | KAN-32 | Booking dialog and My Bookings |
| TB-23 | KAN-33 | Admin panel |
| TB-24 | KAN-34 | README and submission |

## How to work a ticket

1. Read the Jira ticket. Its acceptance checklist is the list of tests to write.
2. Branch from an up-to-date `main`, using the branch name in the ticket, e.g. `feat/TB-14-atomic-seat-reservation-and`.
3. **Red:** write the failing tests only. Run them and confirm they fail for the right reason
   (an assertion or a missing route, not a syntax error). Commit: `test(TB-n): <what the tests cover>`.
4. **Green:** write the smallest code that makes them pass. Run the whole suite. Commit: `feat(TB-n): <what now works>`.
5. **Refactor** only if there is something worth cleaning up, with the suite still green. Commit: `refactor(TB-n): <what changed>`.
6. Push the branch and open a PR using `.github/pull_request_template.md`.
7. Stop after one ticket. Don't start the next one until the PR is merged.

Never put tests and implementation in the same commit. The commit history is graded.

## Commit messages

```
<type>(TB-n): <short summary in the imperative>

<one or two lines on what and why, and how AI helped if it did>

Co-authored-by: Claude <noreply@anthropic.com>
```

Types: `test`, `feat`, `refactor`, `fix`, `chore`, `docs`.
Every commit where AI wrote or changed code carries the `Co-authored-by` trailer, after two newlines.
`.gitmessage` holds the template: `git config commit.template .gitmessage`.

## Pull requests

- Title: `KAN-m [TB-n] <ticket title>`, e.g. `KAN-24 [TB-14] Atomic seat reservation and concurrency test`.
- The description must link the Jira issue: `https://shubhammchaudharyyy.atlassian.net/browse/KAN-m`.
- Fill in every section of the template.
- Merge with a merge commit (`--no-ff`). Never squash or rebase-merge: that erases the red-green history.

## Architecture rules (backend)

- Feature modules under `backend/app/<feature>/`: `router.py` (HTTP only), `service.py` (all business rules),
  `repository.py` (all SQL), `schemas.py` (Pydantic models), `models.py` (SQLAlchemy tables).
- Routers never touch the database directly. Services never import FastAPI.
- Services depend on repository interfaces (Protocols), so unit tests can pass fakes.
- Seat changes are single SQL statements (conditional `UPDATE ... RETURNING`), never read-check-write in Python.
- Money is `Numeric(10, 2)` / `Decimal`, never float. Times are timezone-aware UTC.
- Constraints (unique, CHECK, foreign keys) live in Alembic migrations, not only in Python.
- Errors are raised as domain exceptions and turned into the standard envelope in one place:
  `{"error": {"code", "message", "details", "request_id"}}`.

## Testing rules

- pytest against real PostgreSQL. Never SQLite.
- Normal tests use the `db_session` fixture, which rolls back after each test.
- Concurrency tests use the `committed_db` fixture: real commits, tables truncated afterwards.
- Name tests after the behaviour: `test_booking_more_than_available_returns_409_and_keeps_seats`.
- Frontend: Vitest + React Testing Library.

## Commands

```bash
make db        # start Postgres in Docker (skip if you have a local Postgres on 5432)
make install   # install backend dependencies
make test      # run the backend test suite
make lint      # ruff check and format check
make run       # run the API on http://localhost:8000 (docs at /docs)
```

## Don'ts

- Don't add features, libraries or endpoints that aren't in the ticket or the design doc.
- Don't edit migrations that are already on `main`; add a new one.
- Don't commit `.env` or secrets.
- Don't summarise or edit anything in `prompts/`; those are raw AI chat exports.
