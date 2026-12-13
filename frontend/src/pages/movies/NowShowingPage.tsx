import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchMovies } from '../../api/movies'
import CategoryIcon from '../../components/CategoryIcon'
import { Alert, Button } from '../../components/ui'
import { formatDateTime, formatPrice } from '../../lib/format'

export default function NowShowingPage() {
  const query = useQuery({ queryKey: ['movies'], queryFn: fetchMovies })

  if (query.isPending) {
    return (
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4" aria-busy="true" aria-label="Loading movies">
        {[0, 1, 2, 3].map((i) => <div key={i} className="aspect-[3/4] animate-pulse rounded-3xl bg-white/10" />)}
      </div>
    )
  }
  if (query.isError) {
    return (
      <div className="space-y-3">
        <Alert>{query.error.message}</Alert>
        <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
      </div>
    )
  }
  if (query.data.items.length === 0) {
    return <p className="rounded-3xl border border-dashed border-white/20 p-10 text-center text-lg">No movies are showing right now.</p>
  }

  return (
    <section className="space-y-4">
      <h2 id="now-showing" className="text-2xl font-bold">Now showing</h2>
      <ul aria-labelledby="now-showing" className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {query.data.items.map((m) => (
          <li key={m.title}>
            <Link
              to={`/movies/${encodeURIComponent(m.title)}`}
              className="group flex aspect-[3/4] flex-col justify-between rounded-3xl bg-white/5 p-5 ring-1 ring-white/10 transition hover:bg-white/10 focus-visible:ring-4 focus-visible:ring-[var(--accent)]"
            >
              <CategoryIcon category="movie" className="h-10 w-10 text-[var(--accent)]" />
              <span>
                <span className="block font-display text-2xl leading-tight font-bold">{m.title}</span>
                <span className="mt-2 block text-sm opacity-80">
                  From {formatPrice(m.from_price)} · {m.cinemas} {m.cinemas === 1 ? 'cinema' : 'cinemas'}
                </span>
                <span className="block text-sm opacity-80">Next: {formatDateTime(m.next_show)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
