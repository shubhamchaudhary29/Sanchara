# 2. Reserve seats with one conditional UPDATE

Status: accepted, 11 Dec 2026

## Context

The first booking implementation (TB-13) read the seat count, checked it in Python, then wrote the new count. A concurrency test with 50 buyers racing for 10 seats produced **50 successful bookings**: every request read "10 left" before any of them wrote.

## Decision

Check and take the seats in one statement, inside the booking's transaction:

```sql
UPDATE events
SET seats_available = seats_available - :n
WHERE id = :id AND deleted_at IS NULL AND starts_at > now() AND seats_available >= :n
RETURNING ticket_price;
```

If no row comes back, the service reads the event once to explain why (not found, started, or not enough seats). A `CHECK (seats_available >= 0)` constraint is the safety net underneath.

## Why

Postgres takes a row lock for the UPDATE. Buyers of the same event queue behind each other and each sees the seats the previous one left, while bookings for other events aren't blocked. After the change, the same test books exactly 10, every run.

## Alternatives

- **`SELECT ... FOR UPDATE` then UPDATE:** correct, but two round trips while holding the lock.
- **Optimistic locking with a version column:** correct, but in a sales rush most buyers lose and have to retry.
- **A Redis or in-process lock:** a second system that can disagree with the database. In-process locks also break as soon as there are two API instances.
- **A queue with one booking worker per event:** the right answer at very large scale (a waiting room), but overkill here.

## Consequences

The same pattern is used for adding seats (`seats = seats + n`) and for cancelling, where the status check sits inside the UPDATE so two simultaneous cancels can't both succeed.
