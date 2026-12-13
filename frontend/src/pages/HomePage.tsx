import { Link } from 'react-router-dom'
import CategoryIcon from '../components/CategoryIcon'
import { CATEGORIES } from '../lib/categories'

const tileTone = {
  movie: 'bg-ink text-paper',
  train: 'bg-saffron-dark text-paper',
  bus: 'bg-mint text-paper',
  flight: 'bg-indigo text-paper',
}

/** Four big doors, nothing else. Everything starts from choosing what you're booking. */
export default function HomePage() {
  return (
    <section aria-labelledby="home-title" className="space-y-8">
      <h1 id="home-title" className="text-4xl font-bold sm:text-5xl">What would you like to book?</h1>
      <div className="grid gap-4 sm:grid-cols-2">
        {CATEGORIES.map((c) => (
          <Link
            key={c.key}
            to={c.path}
            className={`group relative flex min-h-44 flex-col justify-between overflow-hidden rounded-[2rem] p-7 transition focus-visible:ring-4 focus-visible:ring-saffron/50 motion-safe:hover:-translate-y-1 ${tileTone[c.key]}`}
          >
            <CategoryIcon category={c.key} className="h-12 w-12" />
            <span>
              <span className="block font-display text-4xl font-bold">{c.label}</span>
              <span className="mt-1 block text-paper">{c.line}</span>
            </span>
            <CategoryIcon category={c.key} className="pointer-events-none absolute -right-6 -bottom-6 h-44 w-44 opacity-15" />
          </Link>
        ))}
      </div>
    </section>
  )
}
