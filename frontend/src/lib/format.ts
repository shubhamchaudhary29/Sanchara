const rupees = (fractionDigits: number) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: 2,
  })

/** "2500.00" -> "₹2,500", "125000.50" -> "₹1,25,000.50" */
export function formatPrice(amount: string | number): string {
  const value = Number(amount)
  return rupees(Number.isInteger(value) ? 0 : 2).format(value)
}

/** In the viewer's own time zone, e.g. "Thu, 28 Jan 2027, 7:00 pm". */
export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(iso))
}

export function seatsLabel(seats: number): string {
  if (seats === 0) return 'Sold out'
  if (seats < 10) return `Only ${seats} ${seats === 1 ? 'seat' : 'seats'} left`
  return `${seats} seats left`
}

/** "5:00 pm" in the viewer's own time zone. */
export function formatTime(iso: string): string {
  return new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit' }).format(new Date(iso))
}

export const categoryLabel: Record<string, string> = {
  movie: 'Movie',
  train: 'Train',
  bus: 'Bus',
  flight: 'Flight',
}

/** "16h", "2h 15m", "45m": how long a journey takes. */
export function formatDuration(startIso: string, endIso: string): string {
  const minutes = Math.max(0, Math.round((Date.parse(endIso) - Date.parse(startIso)) / 60000))
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (!h) return `${m}m`
  return m ? `${h}h ${m}m` : `${h}h`
}

/** "+1 day" when a journey arrives on a later calendar day (viewer's time zone), else "". */
export function dayOffset(startIso: string, endIso: string): string {
  const day = (iso: string) => {
    const d = new Date(iso)
    return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())
  }
  const days = Math.round((day(endIso) - day(startIso)) / 86400000)
  return days > 0 ? `+${days} ${days === 1 ? 'day' : 'days'}` : ''
}
