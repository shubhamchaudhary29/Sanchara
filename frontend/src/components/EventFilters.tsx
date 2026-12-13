import { useEffect, useState } from 'react'
import type { SetURLSearchParams } from 'react-router-dom'
import { useDebounced } from '../lib/useDebounced'

type Props = { params: URLSearchParams; setParams: SetURLSearchParams }

const inputClass =
  'w-full rounded-xl border border-line bg-card px-3 py-2 text-sm outline-none focus:border-saffron focus:ring-2 focus:ring-saffron/30'

function setParam(setParams: SetURLSearchParams, key: string, value: string) {
  setParams(
    (prev) => {
      const next = new URLSearchParams(prev)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    },
    { replace: true },
  )
}

/** A text input whose value reaches the URL only after typing pauses. */
function DebouncedInput({ name, label, params, setParams, type = 'text', ...rest }: Props & {
  name: string
  label: string
  type?: string
  placeholder?: string
  min?: number
}) {
  const [value, setValue] = useState(params.get(name) ?? '')
  const debounced = useDebounced(value, 300)
  const current = params.get(name) ?? ''

  useEffect(() => {
    if (debounced !== current) setParam(setParams, name, debounced)
    // Only react to the debounced value, not to URL changes made elsewhere.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced])

  return (
    <label className="block space-y-1">
      <span className="text-xs font-semibold uppercase tracking-wider text-ink-soft">{label}</span>
      <input
        type={type}
        aria-label={label}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        className={inputClass}
        {...rest}
      />
    </label>
  )
}

const TABS = [
  ['', 'All'],
  ['movie', 'Movies'],
  ['train', 'Trains'],
  ['bus', 'Buses'],
  ['flight', 'Flights'],
] as const

export function CategoryTabs({ params, setParams }: Props) {
  const current = params.get('category') ?? ''
  return (
    <div role="tablist" aria-label="Category" className="flex flex-wrap gap-2">
      {TABS.map(([value, label]) => {
        const selected = current === value
        return (
          <button
            key={label}
            role="tab"
            type="button"
            aria-selected={selected}
            onClick={() => setParam(setParams, 'category', value)}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              selected ? 'bg-ink text-paper' : 'border border-line bg-card text-ink-soft hover:border-saffron'
            }`}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}

const TRIP_TABS = ['train', 'bus', 'flight']

export default function EventFilters({ params, setParams, hideTabs = false }: Props & { hideTabs?: boolean }) {
  const category = params.get('category') ?? ''
  const trips = TRIP_TABS.includes(category)
  const hasFilters = [...params.keys()].some((key) => key !== 'category')

  function clear() {
    setParams(category ? new URLSearchParams({ category }) : new URLSearchParams(), { replace: true })
  }

  return (
    <section className="space-y-4 rounded-3xl border border-line bg-card p-4 sm:p-5">
      {!hideTabs && <CategoryTabs params={params} setParams={setParams} />}
      {/* key: the route inputs start fresh when the tab changes */}
      <div key={category} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2">
          <DebouncedInput name="q" label="Search" type="search"
            placeholder={trips ? 'Train, bus or flight name' : 'Movie, train, bus or flight'}
            params={params} setParams={setParams} />
        </div>
        {trips ? (
          <>
            <DebouncedInput name="origin" label="Leaving from" placeholder="City or station"
              params={params} setParams={setParams} />
            <DebouncedInput name="destination" label="Going to" placeholder="City or station"
              params={params} setParams={setParams} />
            <label className="block space-y-1">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-soft">Travel date</span>
              <input type="date" aria-label="Travel date" value={params.get('date') ?? ''} className={inputClass}
                onChange={(e) => setParam(setParams, 'date', e.target.value)} />
            </label>
          </>
        ) : (
          <>
            <DebouncedInput name="venue" label="Venue" placeholder="City or cinema" params={params} setParams={setParams} />
            <label className="block space-y-1">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-soft">From</span>
              <input type="date" aria-label="From" value={params.get('from') ?? ''} className={inputClass}
                onChange={(e) => setParam(setParams, 'from', e.target.value)} />
            </label>
            <label className="block space-y-1">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-soft">To</span>
              <input type="date" aria-label="To" value={params.get('to') ?? ''} className={inputClass}
                onChange={(e) => setParam(setParams, 'to', e.target.value)} />
            </label>
          </>
        )}
        <DebouncedInput name="min_price" label="Min price (₹)" type="number" min={0} params={params} setParams={setParams} />
        <DebouncedInput name="max_price" label="Max price (₹)" type="number" min={0} params={params} setParams={setParams} />
      </div>
      {hasFilters && (
        <button onClick={clear} className="text-sm font-semibold text-saffron hover:underline">
          Clear filters
        </button>
      )}
    </section>
  )
}
