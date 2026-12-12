# 7. Imports upsert by (source, external_id) and never touch what's been sold

Status: accepted, 12 Dec 2026 (v2)

## Context

v2 fills the catalogue from outside: TMDB (movies), the data.gov.in railway timetable (trains), Duffel's test mode (flights) and a sample routes file (buses). Imports will be run again and again. None of the sources has everything a bookable listing needs: TMDB has no cinemas or showtimes, the timetable has no fares or running days, Duffel's test fares are in pounds from a fictional airline.

## Decision

- Each source returns plain `ListingDraft`s; `ImportService` upserts them by `UNIQUE (source, external_id)`.
- A rerun with nothing new is a no-op: generated values (showtimes, prices, seats) come from a hash of the external id, so they're the same every time.
- Seats are set only when a listing is created. After that they move only through bookings, cancels and add-seats.
- A listing that already has bookings keeps its price, times and route, and is reported as skipped. People bought tickets for that.
- Manual (admin) listings are never touched.
- Outside data is fetched only by `python -m app.imports <source>`, never while serving a request. Tests answer every source from fixtures; nothing touches the network.
- The README says exactly which fields are real and which are generated.

## Alternatives

- **Live lookups at request time:** couples page loads to third-party uptime and rate limits, and makes prices change under people mid-booking.
- **Delete and re-insert on every import:** breaks bookings' foreign keys and history.
- **An admin "Import" button:** dropped in review; a synchronous outbound call inside a web request, for no real gain over the command.
