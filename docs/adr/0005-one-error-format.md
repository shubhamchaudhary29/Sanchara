# 5. One error format for every failure

Status: accepted, 11 Dec 2026

## Decision

Every error response is `{"error": {"code", "message", "details", "request_id"}}`. Services raise small domain exceptions (`NotFoundError`, `ConflictError`, ...) and one set of handlers maps them, plus validation errors, unknown routes and unexpected crashes, to this shape. Unexpected errors are logged with the request id and the client only sees "Something went wrong."

## Why

The brief asks for clear errors. One shape means the frontend has one function that turns any failure into a message. `code` is for programs (`NOT_ENOUGH_SEATS`), `message` is for people, and `details` carries field errors for forms or `{requested, available}` for seats.
