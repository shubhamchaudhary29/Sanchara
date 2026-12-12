# 6. Hold, commit, then charge: the payment state machine

Status: accepted, 12 Dec 2026 (v2)

## Context

v2 takes money through Razorpay. A Razorpay order never expires, so a customer can pay minutes or hours after we stopped holding their seats. The order call is a slow network request that can fail. Checkout's success callback may never reach us if the customer closes the tab. Any of these, handled carelessly, either sells a seat twice or keeps money without giving a ticket.

## Decision

A booking moves `pending_payment → confirmed | expired`, then `confirmed → cancelled`. Every move is one guarded SQL statement:

| Move | Guard |
| --- | --- |
| Book | The v1 seat `UPDATE`, then insert the booking as `pending_payment` (10 minutes, amount in paise) and **commit**. Only then create the order, and store its id `WHERE provider_order_id IS NULL`. |
| Confirm (verify or reconcile) | Insert the payment `ON CONFLICT (provider_payment_id) DO NOTHING`, then `UPDATE bookings SET status = 'confirmed' WHERE id = :b AND status = 'pending_payment' AND provider_order_id = :o` with the event not started. |
| Can't confirm | Same transaction: insert a pending refund for that payment. Seats are never grabbed again. |
| Expire | `FOR UPDATE SKIP LOCKED` picks due holds, flips them to `expired` and returns their seats in one statement. |
| Cancel a paid booking | The v1 cancel `UPDATE`, seat return and a pending refund in one transaction. The refund is sent after commit and retried by `make sweep`. |

Rules that fall out of it:

- No network call while a row lock is held.
- Verify never reads `expires_at`. While a booking is pending its seats are still held, so confirming is safe; the row lock decides between verify and the sweeper.
- Every gateway call uses the amount stored on the booking, never one from the browser.
- One unpaid hold per user per event (a partial unique index) and at most 10 tickets, so nobody can sit on every seat for free.
- Before refunding, Razorpay is asked whether the payment was already refunded, so a retry after a lost reply can't pay out twice.

## Why

The guarantees from v1 (no overselling, no double booking, seats back exactly once) still come from the database, and the new one ("no money without a ticket or a refund") does too: a refund row is written in the same transaction that discovers it's owed. A thread-and-barrier test races a payment against the sweeper; across runs both sides win, and seats, booking and refunds always agree.

## Alternatives

- **Create the order inside the booking transaction:** simpler, but every buyer of that event waits behind an HTTP call, and a timeout rolls the hold back.
- **Re-reserve seats for a late payment:** more customer-friendly in theory, but it can fail (sold out) and turns one decision into two. A refund is always possible.
- **Webhooks:** the right tool in production, but they need a public URL. `make sweep` reconciles orders with Razorpay instead, through the same `record_captured_payment()`, so a webhook would be a thin addition later.
- **Partial refunds:** out of scope; cancelling refunds in full.
