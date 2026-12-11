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

export default function EventFilters({ params, setParams }: Props) {
  const hasFilters = [...params.keys()].length > 0

  return (
    <section className="rounded-3xl border border-line bg-card p-4 sm:p-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2">
          <DebouncedInput name="q" label="Search events" type="search" placeholder="Artist, show or conference"
            params={params} setParams={setParams} />
        </div>
        <DebouncedInput name="venue" label="Venue" placeholder="City or venue" params={params} setParams={setParams} />
        <label className="block space-y-1">
          <span className="text-xs font-semibold uppercase tracking-wider text-ink-soft">Category</span>
          <select
            aria-label="Category"
            value={params.get('category') ?? ''}
            onChange={(e) => setParam(setParams, 'category', e.target.value)}
            className={inputClass}
          >
            <option value="">All categories</option>
            <option value="concert">Concerts</option>
            <option value="conference">Conferences</option>
            <option value="sports">Sports</option>
            <option value="theatre">Theatre</option>
          </select>
        </label>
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
        <DebouncedInput name="min_price" label="Min price (₹)" type="number" min={0} params={params} setParams={setParams} />
        <DebouncedInput name="max_price" label="Max price (₹)" type="number" min={0} params={params} setParams={setParams} />
      </div>
      {hasFilters && (
        <button
          onClick={() => setParams(new URLSearchParams(), { replace: true })}
          className="mt-3 text-sm font-semibold text-saffron hover:underline"
        >
          Clear filters
        </button>
      )}
    </section>
  )
}
