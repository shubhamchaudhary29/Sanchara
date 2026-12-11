# 1. Python and FastAPI for the backend

Status: accepted, 11 Dec 2026

## Context

The brief allows TypeScript, Python or Ruby. Java and Spring Boot, which I know best, are not allowed. The deadline was about two and a half days, and the whole thing had to be built test-first.

## Decision

Python 3.12 with FastAPI, using sync endpoints, SQLAlchemy 2.0 and Alembic.

## Why

- I've built Python backends before, and pytest makes red-green-refactor fast.
- Pydantic does a lot of validation for free. `StrictInt` rejects `"2"` and `2.5` as ticket counts, and `extra="forbid"` stops seats being changed through the update endpoint.
- FastAPI's dependency injection gives clean guards (`user: AdminUser`), much like Spring.
- Sync endpoints are simpler to test. Under load the bottleneck is the database row lock, not Python.

## Alternatives

- **TypeScript + NestJS:** closest to Spring Boot and would share a language with the React app, but learning it would have eaten hours I didn't have.
- **Django:** its admin site and ORM are useful, but heavy for a dozen endpoints, and the ORM hides the exact SQL needed for seat updates.

## Consequences

- Two languages in one repo, so request and response types are written by hand on the frontend; there are only about ten.
