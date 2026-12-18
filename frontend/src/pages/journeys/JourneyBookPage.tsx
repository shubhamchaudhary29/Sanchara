import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { fetchEvents, journeyQuery } from '../../api/events'
import type { Category } from '../../api/types'
import { Alert, Button } from '../../components/ui'
import { categoryInfo } from '../../lib/categories'
import BookFlow from '../book/BookFlow'

/** Booking a journey inside its own section. Finds the trip in the same search the results came from. */
export default function JourneyBookPage({ category }: { category: Exclude<Category, 'movie'> }) {
  const { id } = useParams()
  const [params] = useSearchParams()
  const query = useQuery({
    queryKey: ['events', category, params.toString()],
    queryFn: () => fetchEvents(journeyQuery(category, params)),
  })
  const back = `${categoryInfo(category).path}${params.size ? `?${params}` : ''}`

  if (query.isPending) return <div className="h-40 animate-pulse rounded-3xl bg-line/60" aria-busy="true" aria-label="Loading journey" />
  if (query.isError) {
    return (
      <div className="space-y-3">
        <Alert>{query.error.message}</Alert>
        <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
      </div>
    )
  }
  const trip = query.data.items.find((e) => e.id === id)
  if (!trip) {
    return (
      <div className="space-y-3">
        <p className="text-xl font-bold">That journey isn't available any more.</p>
        <Link to={back} className="underline">Back to results</Link>
      </div>
    )
  }
  return (
    <div className="space-y-4">
      <Link to={back} className="text-sm font-semibold text-ink-soft hover:text-ink">← Back to results</Link>
      <BookFlow event={trip} />
    </div>
  )
}
