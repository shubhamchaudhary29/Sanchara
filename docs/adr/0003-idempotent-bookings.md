# 3. Optional Idempotency-Key on bookings

Status: accepted, 11 Dec 2026

## Context

A booking request can succeed on the server while the response is lost. The client then retries, and without protection the user ends up with two bookings. Disabling the button stops double clicks, not retries.

## Decision

The client may send an `Idempotency-Key` header. Bookings have `UNIQUE (user_id, idempotency_key)`. A repeat with the same key returns the original booking (200) and takes no seats. The seat reservation and the insert share a savepoint, so if a parallel request with the same key wins, the loser's reservation is rolled back and the winner's booking is returned.

The header is optional, so a plain `{"tickets": 2}` request from the brief still works.

## Why

It's the pattern payment APIs use. It holds across API instances because the database enforces it, and it costs one column, one constraint and a few lines of code. The frontend creates one key per booking attempt and reuses it on retry.

## Alternatives

- **No idempotency:** simpler, but double bookings on flaky networks.
- **Rejecting a reused key with a different body:** needs a stored request hash. Left out; changing the ticket count in the UI creates a new key instead.
