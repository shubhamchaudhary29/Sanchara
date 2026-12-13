# Test report

## v2.5 (branch `v2`, after TB-94)

Generated from real runs on 13 Dec 2026.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 436 | all passing | 96% of app code (2,647 statements, 94 missed) |
| Frontend (Vitest + React Testing Library) | 109 in 21 files | all passing | |

**Live check** against a running API (console email):

| Check | Result |
| --- | --- |
| `/api/health` | carries `nosniff`, `DENY` and `no-referrer` |
| Sign up with a 120-byte password | 422 on `password` |
| Admin creates a listing named `Bad\nName` | 422 |
| `logout-all` | 204, then the old token gets 401 |
| 11 wrong logins for one email from one IP | ten 401s, then 429 |
| `/docs` with `EXPOSE_DOCS` on | 200 |


## v2.4 (branch `v2`, after TB-81)

Generated from real runs on 13 Dec 2026.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 375 | all passing | 96% of app code (2,455 statements, 98 missed) |
| Frontend (Vitest + React Testing Library) | 106 in 20 files | all passing | |

**Live run** (API on a fresh Postgres, emails printed to the console, Chrome driven by Playwright):

- the landing page shows for visitors
- `/flights` while logged out goes to login, then back to `/flights`
- booking a flight shows the booked pop-up
- My bookings renders its tabs and rows, View ticket opens the full ticket, and it fits a 390px phone
- no console errors

The run found one bug. The ticket email was never sent, because the background task ran before the request committed. `test_confirmation_after_commit.py` reproduces it with real commits. After the fix, a live booking was mailed.

One full-suite run showed a single failure that didn't reproduce in the next four runs. I'm noting it here rather than hiding it.


## v2.3 (branch `v2`, after TB-74)

Generated from real runs on 13 Dec 2026.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 363 | all passing | 97% of app code (2,321 statements, 79 missed) |
| Frontend (Vitest + React Testing Library) | 93 in 19 files | all passing | |

What v2.3 added:

- sign-up with an emailed code (`tests/test_auth_signup.py`), including the parallel-guessing test
- the email sender and its daily cap, including 20 parallel sends (`tests/email/`)
- Google sign-in and linking rules (`tests/test_auth_google.py`)
- the 7-day token
- on the frontend: the verify-email page and the Google button

A live check against a running API (console email) also passed:

- register returns 202, and the code shows up in the API log
- login before verifying returns 401
- an immediate resend returns 429 with `retry_after` 59
- the right code returns 200, after which login returns 200
- `/api/auth/google` without a client id returns 503
- the browser flow from Register to Check your email to home, with no console errors


## v2.2 (branch `v2`, after TB-65)

Generated from real runs on 13 Dec 2026. CI runs the same suites on every pull request into `v2`.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 337 | all passing | 97% of app code (2,016 statements, 63 missed; CI floor: 90%) |
| Frontend (Vitest + React Testing Library) | 80 in 17 files | all passing | pages, flows and the API client |

What v2.1 and v2.2 added: vendor applications, review moves, ownership and suspension (the backend tests behind them); seat layouts, booking chosen seats, a taken seat returning 409 `SEAT_TAKEN`, and seats being released on cancel, expiry and sweep; and on the frontend the category sections, the movie flow, the seat map, journey search, tickets, error pop-ups and the vendor and admin screens.


## v2 (branch `v2`)

Generated from real runs on 12 Dec 2026. CI runs the same suites on every pull request into `v2`.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 234 | all passing | 97% of app code (CI floor: 90%) |
| Frontend (Vitest + React Testing Library) | 53 | all passing | component and client behaviour |

New concurrency tests in v2, all with real commits and overlapping transactions:

- `test_two_sweepers_at_once_release_every_seat_exactly_once`: two sweepers race over 30 expired holds in small batches; every seat comes back exactly once.
- `test_a_payment_racing_the_sweeper_has_exactly_one_outcome`: a payment and the sweeper hit the same just-expired hold at once, 15 times. Either the booking is confirmed (seats stay taken, no refund) or it is expired with its seats back and a refund queued. A probe run of 30 saw both sides win (18 confirmed, 12 expired and refunded).
- `test_the_hold_is_committed_before_razorpay_is_called`: while the order call runs, a second connection already sees the committed hold.

A live run against Postgres with Razorpay unreachable from the workspace showed the failure path end to end: booking answered `503 PAYMENT_UNAVAILABLE`, the booking was marked expired and the seats went back on sale (45 before, 45 after).

### Backend coverage (v2)

```
Name                           Stmts   Miss  Cover   Missing
------------------------------------------------------------
app/__init__.py                    0      0   100%
app/auth/__init__.py               0      0   100%
app/auth/dependencies.py          28      2    93%   27-28
app/auth/models.py                15      0   100%
app/auth/repository.py            24      0   100%
app/auth/router.py                14      0   100%
app/auth/schemas.py               21      0   100%
app/auth/service.py               17      0   100%
app/bookings/__init__.py           0      0   100%
app/bookings/models.py            26      0   100%
app/bookings/repository.py        58      4    93%   59-61, 143
app/bookings/router.py            51      0   100%
app/bookings/schemas.py           50      0   100%
app/bookings/service.py           73      2    97%   74-75
app/core/__init__.py               0      0   100%
app/core/config.py                23      0   100%
app/core/db.py                    23      8    65%   33-41
app/core/errors.py                34      0   100%
app/core/handlers.py              43      0   100%
app/core/security.py               8      2    75%   13-14
app/core/tokens.py                19      0   100%
app/events/__init__.py             0      0   100%
app/events/models.py              30      0   100%
app/events/repository.py          86      0   100%
app/events/router.py              37      0   100%
app/events/schemas.py             77      0   100%
app/events/service.py             84      0   100%
app/health/__init__.py             0      0   100%
app/health/router.py              13      0   100%
app/imports/__init__.py            0      0   100%
app/imports/__main__.py           31      6    81%   39, 46-49, 53
app/imports/bus_sample.py         25      0   100%
app/imports/duffel.py             55      0   100%
app/imports/repository.py         18      0   100%
app/imports/service.py            45      1    98%   33
app/imports/sources.py            25      0   100%
app/imports/tmdb.py               42      0   100%
app/imports/trains_csv.py         74      1    99%   68
app/main.py                       20      0   100%
app/payments/__init__.py           0      0   100%
app/payments/checkout.py          47      1    98%   88
app/payments/dependencies.py      15      4    73%   13, 20-25
app/payments/gateway.py           15      0   100%
app/payments/models.py            26      0   100%
app/payments/money.py              6      0   100%
app/payments/razorpay.py          34      3    91%   27-28, 54
app/payments/refunds.py           42      0   100%
app/payments/repository.py        51      0   100%
app/payments/router.py            24      1    96%   34
app/payments/service.py           31      1    97%   39
app/payments/signatures.py         5      0   100%
app/payments/sweep.py             54      6    89%   36, 50-51, 84-85, 89
app/seed_admin.py                 23     10    57%   24-34, 38
------------------------------------------------------------
TOTAL                           1562     52    97%
```

## v1 (tag `v1-submission`)

Generated from real runs on 11 Dec 2026. CI runs the same suites on every pull request.

| Suite | Tests | Result | Coverage |
| --- | --- | --- | --- |
| Backend (pytest on PostgreSQL 16) | 108 | all passing in 9.84 s | 96.8% of app code (CI floor: 90%) |
| Frontend (Vitest + React Testing Library) | 39 | all passing | component and client behaviour |

## The concurrency tests

These are the ones that matter most for a ticketing system. They run real, overlapping transactions against Postgres (no rollback fixture):

- `test_fifty_buyers_for_ten_seats_sell_exactly_ten`: 50 buyers race for 10 seats. Exactly 10 bookings succeed and seats end at 0. Against the first, read-check-write version of booking (TB-13), this test produced **50 bookings for 10 seats**, which is how the atomic `UPDATE` in TB-14 was justified.
- `test_bulk_buyers_never_push_seats_below_zero`: 50 buyers of 3 tickets each for 10 seats. Exactly 3 succeed and 1 seat is left.
- `test_two_parallel_requests_with_the_same_key_create_one_booking`: 5 identical requests with one Idempotency-Key make one booking.
- `test_two_parallel_cancels_return_the_seats_only_once`: 5 simultaneous cancels of one booking return its seats once.

## Backend coverage

```
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
app/__init__.py                  0      0   100%
app/auth/__init__.py             0      0   100%
app/auth/dependencies.py        28      2    93%   27-28
app/auth/models.py              15      0   100%
app/auth/repository.py          24      0   100%
app/auth/router.py              14      0   100%
app/auth/schemas.py             21      0   100%
app/auth/service.py             17      0   100%
app/bookings/__init__.py         0      0   100%
app/bookings/models.py          22      0   100%
app/bookings/repository.py      40      1    98%   49
app/bookings/router.py          25      0   100%
app/bookings/schemas.py         36      0   100%
app/bookings/service.py         58      0   100%
app/core/__init__.py             0      0   100%
app/core/config.py              15      0   100%
app/core/db.py                  23      9    61%   22, 33-41
app/core/errors.py              28      0   100%
app/core/handlers.py            43      0   100%
app/core/security.py             8      2    75%   13-14
app/core/tokens.py              19      0   100%
app/events/__init__.py           0      0   100%
app/events/models.py            22      0   100%
app/events/repository.py        81      0   100%
app/events/router.py            37      0   100%
app/events/schemas.py           54      0   100%
app/events/service.py           60      0   100%
app/health/__init__.py           0      0   100%
app/health/router.py            13      0   100%
app/main.py                     18      0   100%
app/seed_admin.py               23     10    57%   24-34, 38
----------------------------------------------------------
TOTAL                          744     24    97%
```

`app/core/db.py` and `app/seed_admin.py` show lower coverage because tests replace the real session factory with a rolled-back one and the seed command's CLI entry point isn't run by the suite.

## Backend tests by file

<details><summary><code>tests/test_auth_guards.py</code> (7)</summary>

- `test_a_valid_token_reaches_the_route_as_that_user`
- `test_missing_token_returns_401`
- `test_expired_token_returns_401`
- `test_tampered_token_returns_401`
- `test_token_for_a_user_that_no_longer_exists_returns_401`
- `test_a_normal_user_on_an_admin_route_gets_403`
- `test_an_admin_reaches_admin_routes`

</details>

<details><summary><code>tests/test_auth_login.py</code> (3)</summary>

- `test_valid_login_returns_a_signed_token_for_that_user`
- `test_wrong_password_returns_401`
- `test_unknown_email_gets_exactly_the_same_error_as_a_wrong_password`

</details>

<details><summary><code>tests/test_auth_register.py</code> (6)</summary>

- `test_register_creates_a_user_and_never_returns_the_hash`
- `test_register_with_an_existing_email_returns_409`
- `test_register_ignores_a_role_field_in_the_body`
- `test_register_rejects_an_invalid_email`
- `test_register_rejects_a_password_shorter_than_8_characters`
- `test_service_hashes_the_password_and_always_creates_a_normal_user`

</details>

<details><summary><code>tests/test_booking_model.py</code> (7)</summary>

- `test_a_booking_stores_user_event_tickets_total_time_and_status`
- `test_database_rejects_zero_tickets`
- `test_database_rejects_an_unknown_status`
- `test_idempotency_key_is_unique_per_user`
- `test_bookings_without_a_key_and_other_users_keys_do_not_clash`
- `test_an_event_with_bookings_cannot_be_hard_deleted`
- `test_booking_ids_are_uuids`

</details>

<details><summary><code>tests/test_bookings_book.py</code> (7)</summary>

- `test_booking_succeeds_records_the_total_and_takes_the_seats`
- `test_ticket_count_must_be_a_whole_number_of_at_least_one`
- `test_booking_more_than_available_returns_409_and_keeps_seats`
- `test_an_event_that_has_started_cannot_be_booked`
- `test_booking_an_unknown_event_returns_404`
- `test_the_total_keeps_the_price_at_booking_time`
- `test_booking_requires_login`

</details>

<details><summary><code>tests/test_bookings_cancel.py</code> (6)</summary>

- `test_the_booker_cancels_and_the_seats_come_back`
- `test_another_user_cannot_cancel_my_booking`
- `test_a_booking_cannot_be_cancelled_twice`
- `test_a_booking_cannot_be_cancelled_after_the_event_starts`
- `test_cancelling_an_unknown_booking_returns_404`
- `test_two_parallel_cancels_return_the_seats_only_once`

</details>

<details><summary><code>tests/test_bookings_concurrency.py</code> (2)</summary>

- `test_fifty_buyers_for_ten_seats_sell_exactly_ten`
- `test_bulk_buyers_never_push_seats_below_zero`

</details>

<details><summary><code>tests/test_bookings_idempotency.py</code> (4)</summary>

- `test_repeating_a_request_with_the_same_key_returns_the_same_booking`
- `test_a_new_key_is_a_new_booking`
- `test_requests_without_the_header_work_as_normal_bookings`
- `test_two_parallel_requests_with_the_same_key_create_one_booking`

</details>

<details><summary><code>tests/test_bookings_mine.py</code> (4)</summary>

- `test_lists_only_my_bookings_newest_first`
- `test_can_cancel_is_true_only_for_confirmed_bookings_of_upcoming_events`
- `test_my_bookings_are_paginated`
- `test_my_bookings_requires_login`

</details>

<details><summary><code>tests/test_config.py</code> (2)</summary>

- `test_settings_refuse_to_load_without_jwt_secret`
- `test_settings_read_values_from_the_environment`

</details>

<details><summary><code>tests/test_cors.py</code> (2)</summary>

- `test_preflight_from_the_frontend_origin_is_allowed`
- `test_an_unknown_origin_is_not_allowed`

</details>

<details><summary><code>tests/test_errors.py</code> (6)</summary>

- `test_validation_error_has_the_standard_envelope`
- `test_domain_conflict_maps_to_409_with_its_code`
- `test_domain_not_found_maps_to_404`
- `test_unknown_route_returns_404_envelope`
- `test_unhandled_error_returns_500_without_leaking_details`
- `test_request_id_from_the_client_is_echoed_back`

</details>

<details><summary><code>tests/test_event_model.py</code> (5)</summary>

- `test_an_event_round_trips_with_exact_money_and_utc_time`
- `test_database_rejects_negative_seats`
- `test_database_rejects_a_duplicate_code`
- `test_database_rejects_a_negative_price`
- `test_database_rejects_an_unknown_category`

</details>

<details><summary><code>tests/test_events_add_seats.py</code> (5)</summary>

- `test_admin_adds_seats_to_an_event`
- `test_adding_seats_reopens_a_sold_out_event`
- `test_seats_must_be_a_whole_number_of_at_least_one`
- `test_adding_seats_to_an_unknown_event_returns_404`
- `test_a_normal_user_cannot_add_seats`

</details>

<details><summary><code>tests/test_events_create.py</code> (6)</summary>

- `test_admin_creates_an_event`
- `test_duplicate_code_returns_409`
- `test_start_time_in_the_past_returns_422`
- `test_negative_price_or_seats_return_422`
- `test_a_normal_user_cannot_create_events`
- `test_creating_an_event_requires_login`

</details>

<details><summary><code>tests/test_events_delete.py</code> (6)</summary>

- `test_soft_delete_hides_the_event_but_keeps_the_row`
- `test_confirmed_bookings_block_the_delete`
- `test_an_event_with_only_cancelled_bookings_can_be_deleted`
- `test_a_deleted_event_cannot_be_booked_or_deleted_again`
- `test_deleting_an_unknown_event_returns_404`
- `test_a_normal_user_cannot_delete_events`

</details>

<details><summary><code>tests/test_events_list.py</code> (6)</summary>

- `test_lists_only_upcoming_events_that_are_not_deleted`
- `test_events_are_sorted_soonest_first`
- `test_pagination_uses_limit_and_offset`
- `test_limit_is_capped_at_100`
- `test_can_book_is_false_when_sold_out`
- `test_listing_events_requires_login`

</details>

<details><summary><code>tests/test_events_search.py</code> (8)</summary>

- `test_search_by_name_is_a_case_insensitive_partial_match`
- `test_search_by_venue`
- `test_search_by_category`
- `test_search_by_date_range_uses_ist_calendar_days`
- `test_search_by_price_range_is_inclusive`
- `test_filters_combine_with_and`
- `test_search_never_returns_past_or_deleted_events`
- `test_reversed_ranges_and_unknown_category_return_422`

</details>

<details><summary><code>tests/test_events_update.py</code> (7)</summary>

- `test_admin_updates_an_events_details`
- `test_changing_to_a_code_another_event_uses_returns_409`
- `test_keeping_the_same_code_is_allowed`
- `test_seats_cannot_be_changed_through_update`
- `test_moving_the_start_into_the_past_returns_422`
- `test_unknown_event_returns_404`
- `test_a_normal_user_cannot_update_events`

</details>

<details><summary><code>tests/test_health.py</code> (2)</summary>

- `test_health_returns_ok_when_database_is_reachable`
- `test_health_returns_503_when_database_is_unreachable`

</details>

<details><summary><code>tests/test_users.py</code> (7)</summary>

- `test_password_hash_verifies_and_is_not_the_plain_password`
- `test_wrong_password_does_not_verify`
- `test_repository_stores_email_lowercase`
- `test_email_is_unique_regardless_of_case`
- `test_database_rejects_duplicate_email_in_any_case`
- `test_database_rejects_unknown_role`
- `test_seed_admin_creates_one_admin_and_is_safe_to_rerun`

</details>

## Frontend tests by file

<details><summary><code>src/pages/AdminPage.test.tsx</code> (6)</summary>

- creates an event from the form
- checks the form before calling the server
- shows a duplicate code error on the code field
- edits an event without sending seats
- confirms before deleting and shows why a delete was refused
- adds seats to an event

</details>

<details><summary><code>src/pages/EventsPage.test.tsx</code> (7)</summary>

- shows upcoming events with rupee prices and seat counts
- marks sold-out events
- searches by name once typing pauses, not on every keystroke
- filters by category
- restores filters from the URL on load
- explains when nothing matches
- shows an error with a retry button when loading fails

</details>

<details><summary><code>src/pages/RegisterPage.test.tsx</code> (3)</summary>

- shows the server field error next to the field
- shows a clear message when the email is already registered
- sends the user to the login page after signing up

</details>

<details><summary><code>src/pages/LoginPage.test.tsx</code> (3)</summary>

- shows the server message when the email or password is wrong
- stores the token and goes to the events page after logging in
- disables the button while the request is in flight

</details>

<details><summary><code>src/components/BookButton.test.tsx</code> (6)</summary>

- is disabled and says "Sold out" when no seats are left
- is disabled and says "Started" once the event has begun
- books the chosen number of tickets and shows the live total
- reuses the same Idempotency-Key when retrying after a failure
- explains when the seats ran out in the meantime
- never offers more tickets than are left (and at most 10)

</details>

<details><summary><code>src/pages/MyBookingsPage.test.tsx</code> (3)</summary>

- lists my bookings with totals, and Cancel only where it is allowed
- asks before cancelling, then cancels and refreshes the list
- has a friendly empty state

</details>

<details><summary><code>src/components/ProtectedRoute.test.tsx</code> (5)</summary>

- sends logged-out visitors to the login page
- treats an expired token as logged out
- lets logged-in users through
- keeps normal users out of the admin panel
- lets admins into the admin panel

</details>

<details><summary><code>src/lib/format.test.ts</code> (2)</summary>

- shows prices in rupees with Indian digit grouping
- describes seat availability in words

</details>

<details><summary><code>src/api/client.test.ts</code> (4)</summary>

- sends the bearer token and JSON body, and returns the parsed response
- turns the error envelope into an ApiError with code, message and details
- calls onUnauthorized when the server says the session is no longer valid
- reports a network failure as a readable ApiError

</details>

## Running them yourself

```bash
make db && make install
make test        # backend
make web-test    # frontend: lint, type check and build, tests
```
