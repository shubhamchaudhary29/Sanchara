import type { SeatMap } from '../../api/types'

type Props = {
  map: SeatMap
  selected: string[]
  onToggle: (label: string) => void
}

/** The seat map. Every state is in words for screen readers and in a legend, not colour alone. */
export default function SeatPicker({ map, selected, onToggle }: Props) {
  const rows = Array.from({ length: map.rows }, (_, r) => map.seats.filter((s) => s.row === r).sort((a, b) => a.col - b.col))

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto pb-2">
        <div className="mx-auto w-max space-y-1.5">
          {rows.map((seats, r) => (
            <div key={r} className="flex items-center gap-1.5">
              {seats.map((s) => {
                const on = selected.includes(s.label)
                return (
                  <span key={s.label} className={`flex ${map.aisles_after.includes(s.col + 1) ? 'mr-5' : ''}`}>
                    <button
                      type="button"
                      aria-label={`Seat ${s.label}${s.taken ? ', taken' : ''}`}
                      aria-pressed={on}
                      disabled={s.taken}
                      onClick={() => onToggle(s.label)}
                      className={`h-9 min-w-9 rounded-lg px-1 text-[11px] font-semibold tabular-nums transition ${
                        s.taken
                          ? 'cursor-not-allowed bg-current/10 opacity-40 line-through'
                          : on
                            ? 'bg-[var(--accent)] text-[var(--on-accent)]'
                            : 'ring-1 ring-[var(--accent)] hover:bg-[var(--accent)]/20'
                      }`}
                    >
                      {s.label}
                    </button>
                  </span>
                )
              })}
            </div>
          ))}
        </div>
      </div>
      {map.scheme === 'movie' && (
        <div className="mx-auto max-w-md text-center">
          <div className="h-1.5 rounded-full bg-[var(--accent)] opacity-70" />
          <p className="mt-1 text-xs tracking-widest uppercase opacity-80">Screen this way</p>
        </div>
      )}
      <ul className="flex justify-center gap-5 text-xs" aria-label="Legend">
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded ring-1 ring-[var(--accent)]" />Available</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-[var(--accent)]" />Selected</li>
        <li className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-current/10 opacity-40" />Taken</li>
      </ul>
    </div>
  )
}
