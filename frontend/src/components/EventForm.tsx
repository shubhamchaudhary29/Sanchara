import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from '../api'
import type { EventInput } from '../api/admin'
import { TRANSPORT } from '../api/types'
import type { Category, Event } from '../api/types'
import { categoryLabel } from '../lib/format'
import { Alert, Button, Field } from './ui'

type Values = Record<
  'code' | 'name' | 'venue' | 'category' | 'starts' | 'price' | 'seats' | 'origin' | 'destination' | 'arrives' | 'operator',
  string
>

const isTrip = (category: string) => TRANSPORT.includes(category as Category)

/** "2027-03-01T14:00:00Z" -> the viewer's local "2027-03-01T19:30" for <input type="datetime-local">. */
function toLocalInput(iso: string): string {
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** The same rules the server enforces, so mistakes show up before a round trip. */
function validate(v: Values, creating: boolean): Record<string, string> {
  const errors: Record<string, string> = {}
  if (!v.code.trim()) errors.code = 'Code is required'
  if (!v.name.trim()) errors.name = 'Name is required'
  if (!v.venue.trim()) errors.venue = 'Venue is required'
  if (!v.starts) errors.starts = 'Start time is required'
  else if (new Date(v.starts).getTime() <= Date.now()) errors.starts = 'Must be in the future'
  if (isTrip(v.category)) {
    if (!v.origin.trim()) errors.origin = 'Where it leaves from is required'
    if (!v.destination.trim()) errors.destination = 'Where it goes is required'
    if (!v.arrives) errors.arrives = 'Arrival time is required'
    else if (v.starts && new Date(v.arrives).getTime() <= new Date(v.starts).getTime()) {
      errors.arrives = 'Must be after departure'
    }
  }
  if (v.price === '') errors.price = 'Price is required'
  else if (Number(v.price) < 0) errors.price = "Price can't be negative"
  else if (!/^\d+(\.\d{1,2})?$/.test(v.price)) errors.price = 'Use at most 2 decimal places'
  if (creating) {
    if (v.seats === '') errors.seats = 'Seats are required'
    else if (!/^\d+$/.test(v.seats)) errors.seats = 'Use a whole number of 0 or more'
  }
  return errors
}

const serverField: Record<string, keyof Values> = {
  code: 'code', name: 'name', venue: 'venue', category: 'category',
  starts_at: 'starts', ticket_price: 'price', seats_available: 'seats',
  origin: 'origin', destination: 'destination', arrives_at: 'arrives', operator: 'operator',
}

export default function EventForm({
  event,
  onSubmit,
  onCancel,
  categories = ['movie', 'train', 'bus', 'flight'],
}: {
  event?: Event
  /** The categories that may be picked; a vendor only gets the ones it was approved for. */
  categories?: Category[]
  onSubmit: (input: EventInput) => Promise<unknown>
  onCancel: () => void
}) {
  const creating = !event
  const [values, setValues] = useState<Values>({
    code: event?.code ?? '',
    name: event?.name ?? '',
    venue: event?.venue ?? '',
    category: event?.category ?? categories[0],
    starts: event ? toLocalInput(event.starts_at) : '',
    price: event ? String(Number(event.ticket_price)) : '',
    seats: '',
    origin: event?.origin ?? '',
    destination: event?.destination ?? '',
    arrives: event?.arrives_at ? toLocalInput(event.arrives_at) : '',
    operator: event?.operator ?? '',
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const set = (field: keyof Values) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  async function submit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const found = validate(values, creating)
    setErrors(found)
    if (Object.keys(found).length) return
    const trip = isTrip(values.category)

    const input: EventInput = {
      code: values.code.trim(),
      name: values.name.trim(),
      venue: values.venue.trim(),
      category: values.category as Category,
      starts_at: new Date(values.starts).toISOString(),
      ticket_price: values.price,
      // A movie sends no route; switching a trip to a movie clears it.
      origin: trip ? values.origin.trim() : null,
      destination: trip ? values.destination.trim() : null,
      arrives_at: trip ? new Date(values.arrives).toISOString() : null,
      operator: trip ? values.operator.trim() || null : null,
      ...(creating ? { seats_available: Number(values.seats) } : {}),
    }
    setSaving(true)
    try {
      await onSubmit(input)
    } catch (err) {
      if (err instanceof ApiError && err.code === 'EVENT_CODE_TAKEN') setErrors({ code: err.message })
      else if (err instanceof ApiError && err.status === 422) {
        const mapped: Record<string, string> = {}
        for (const [field, message] of Object.entries(err.fieldErrors())) {
          mapped[serverField[field] ?? field] = message
        }
        setErrors(mapped)
        if (!Object.keys(mapped).length) setFormError(err.message)
      } else setFormError(err instanceof ApiError ? err.message : 'Something went wrong.')
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4 rounded-3xl border border-line bg-card p-6">
      <h2 className="text-2xl font-bold">{creating ? 'New event' : `Edit ${event.name}`}</h2>
      {formError && <Alert>{formError}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="code" label="Code" value={values.code} onChange={set('code')} error={errors.code}
          placeholder="e.g. CP-DEL-2027" />
        <Field id="name" label="Name" value={values.name} onChange={set('name')} error={errors.name} />
        <Field id="venue" label="Venue" value={values.venue} onChange={set('venue')} error={errors.venue} />
        <div className="space-y-1.5">
          <label htmlFor="category" className="block text-sm font-semibold">Category</label>
          <select id="category" value={values.category} onChange={set('category')}
            className="w-full rounded-xl border border-line bg-card px-4 py-2.5 text-base outline-none focus:border-saffron">
            {categories.map((c) => <option key={c} value={c}>{categoryLabel[c]}</option>)}
          </select>
        </div>
        <Field id="starts" label="Starts at" type="datetime-local" value={values.starts}
          onChange={set('starts')} error={errors.starts} />
        {isTrip(values.category) && (
          <>
            <Field id="origin" label="From" value={values.origin} onChange={set('origin')} error={errors.origin}
              placeholder="e.g. New Delhi" />
            <Field id="destination" label="To" value={values.destination} onChange={set('destination')}
              error={errors.destination} placeholder="e.g. Mumbai Central" />
            <Field id="arrives" label="Arrives at" type="datetime-local" value={values.arrives}
              onChange={set('arrives')} error={errors.arrives} />
            <Field id="operator" label="Operator" value={values.operator} onChange={set('operator')}
              error={errors.operator} placeholder="Airline, railway or bus company" />
          </>
        )}
        <Field id="price" label="Ticket price (₹)" type="number" min={0} step="0.01" value={values.price}
          onChange={set('price')} error={errors.price} />
        {creating && (
          <Field id="seats" label="Seats available" type="number" min={0} step={1} value={values.seats}
            onChange={set('seats')} error={errors.seats} />
        )}
      </div>
      {!creating && (
        <p className="text-sm text-ink-soft">To change seats, use “Add seats” in the table.</p>
      )}
      <div className="flex gap-2">
        <Button type="submit" disabled={saving}>
          {saving ? 'Saving…' : creating ? 'Create event' : 'Save changes'}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel} disabled={saving}>Cancel</Button>
      </div>
    </form>
  )
}
