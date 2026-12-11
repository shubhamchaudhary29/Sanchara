# 4. Soft-delete events, and refuse while confirmed bookings exist

Status: accepted, 11 Dec 2026

## Context

The brief says admins can delete events but doesn't say what happens to existing bookings.

## Decision

Deleting sets `deleted_at`. Deleted events disappear from the list, search, booking and edits. The delete is refused with 409 `EVENT_HAS_BOOKINGS` while any confirmed booking exists; events with only cancelled bookings can be deleted. The check and the delete are one statement (`UPDATE ... WHERE NOT EXISTS (confirmed bookings)`).

## Why

Booking history should always point at a real event, and the bookings table's foreign key is `ON DELETE RESTRICT`. Silently cancelling people's bookings as a side effect of a delete would be surprising and irreversible.

## Alternatives

- **Hard delete, cascading to bookings:** loses history.
- **Hard delete, blocked by any booking:** an event with only cancelled bookings could never be removed.
