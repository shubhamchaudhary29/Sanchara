import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { fetchEvents } from '../api/events'
import type { Category } from '../api/types'
import BookButton from '../components/BookButton'
import EventCard from '../components/EventCard'
import EventFilters from '../components/EventFilters'
import { Alert, Button } from '../components/ui'

/** Listings with search. Inside a category section, `category` pins the list to it. */
export default function EventsPage({ category }: { category?: Category }) {
  const [urlParams, setParams] = useSearchParams()
  const params = new URLSearchParams(urlParams)
  if (category) params.set('category', category)
  const query = useQuery({
    queryKey: ['events', params.toString()],
    queryFn: () => fetchEvents(params),
    placeholderData: keepPreviousData,
  })

  return (
    <div className="space-y-6">
      {!category && (
        <div>
          <h1 className="text-4xl font-bold">Where to next?</h1>
          <p className="mt-1 text-ink-soft">Movies, trains, buses and flights. Book in a few taps.</p>
        </div>
      )}

      <EventFilters params={params} setParams={setParams} hideTabs={Boolean(category)} />

      {query.isPending ? (
        <div className="grid gap-4 md:grid-cols-2" aria-busy="true" aria-label="Loading events">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-40 animate-pulse rounded-3xl bg-line/60" />
          ))}
        </div>
      ) : query.isError ? (
        <div className="space-y-3">
          <Alert>{query.error.message}</Alert>
          <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : query.data.items.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-line p-10 text-center">
          <p className="font-display text-2xl font-bold">No events found</p>
          <p className="mt-1 text-ink-soft">Try a different search or clear the filters.</p>
        </div>
      ) : (
        <>
          <p className="text-sm text-ink-soft">
            {query.data.total} upcoming {query.data.total === 1 ? 'event' : 'events'}
          </p>
          <div className="grid gap-4 md:grid-cols-2">
            {query.data.items.map((event) => (
              <EventCard key={event.id} event={event} action={<BookButton event={event} />} />
            ))}
          </div>
        </>
      )}
    </div>
  )
}
