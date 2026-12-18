import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { fetchMovieShows } from '../../api/movies'
import { Alert, Button } from '../../components/ui'
import BookFlow from '../book/BookFlow'

/** Booking a show, inside the movie section so it keeps the cinema look. Reuses the movie page's data. */
export default function MovieBookPage() {
  const { title = '', id } = useParams()
  const query = useQuery({ queryKey: ['movie-shows', title], queryFn: () => fetchMovieShows(title) })

  if (query.isPending) return <div className="h-40 animate-pulse rounded-3xl bg-white/10" aria-busy="true" aria-label="Loading show" />
  if (query.isError) {
    return (
      <div className="space-y-3">
        <Alert>{query.error.message}</Alert>
        <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
      </div>
    )
  }
  const show = query.data.items.find((e) => e.id === id)
  if (!show) {
    return (
      <div className="space-y-3">
        <p className="text-xl font-bold">That show isn't available any more.</p>
        <Link to={`/movies/${encodeURIComponent(title)}`} className="underline">Pick another showtime</Link>
      </div>
    )
  }
  return <BookFlow event={show} />
}
