import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError } from '../api'
import { addSeats, createEvent, deleteEvent, fetchAdminEvents, updateEvent } from '../api/admin'
import type { Event } from '../api/types'
import EventForm from '../components/EventForm'
import { Alert, Button } from '../components/ui'
import { formatDateTime, formatPrice } from '../lib/format'
import VendorsTab from './admin/VendorsTab'

const TABS = [
  ['listings', 'Listings'],
  ['vendors', 'Vendors'],
] as const

export default function AdminPage() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'vendors' ? 'vendors' : 'listings'

  return (
    <div className="space-y-6">
      <h1 className="text-4xl font-bold">Admin</h1>
      <div role="tablist" aria-label="Admin sections" className="flex gap-2">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            type="button"
            aria-selected={tab === key}
            onClick={() => setParams(key === 'listings' ? {} : { tab: key })}
            className={`rounded-full px-6 py-3 text-base font-semibold ${tab === key ? 'bg-ink text-paper' : 'ring-1 ring-line hover:ring-ink-soft'}`}
          >
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel" aria-label={tab === 'vendors' ? 'Vendors' : 'Listings'}>
        {tab === 'vendors' ? <VendorsTab /> : <ListingsTab />}
      </div>
    </div>
  )
}

type Editing = { mode: 'create' } | { mode: 'edit'; event: Event } | null

function ListingsTab() {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: ['admin-events'], queryFn: fetchAdminEvents })
  const [editing, setEditing] = useState<Editing>(null)

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['admin-events'] })
    queryClient.invalidateQueries({ queryKey: ['events'] })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <p className="text-ink-soft">Create, edit and remove events, and release more seats.</p>
        {!editing && <Button onClick={() => setEditing({ mode: 'create' })}>New event</Button>}
      </div>

      {editing && (
        <EventForm
          key={editing.mode === 'edit' ? editing.event.id : 'new'}
          event={editing.mode === 'edit' ? editing.event : undefined}
          onCancel={() => setEditing(null)}
          onSubmit={async (input) => {
            if (editing.mode === 'edit') {
              // The edit form has no seats field; seats change only via "Add seats".
              await updateEvent(editing.event.id, input)
            } else {
              await createEvent(input)
            }
            setEditing(null)
            refresh()
          }}
        />
      )}

      {query.isPending ? (
        <div className="h-40 animate-pulse rounded-3xl bg-line/60" aria-busy="true" />
      ) : query.isError ? (
        <Alert>{query.error.message}</Alert>
      ) : query.data.items.length === 0 ? (
        <p className="rounded-3xl border border-dashed border-line p-10 text-center text-ink-soft">
          No upcoming events yet. Create the first one.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-3xl border border-line bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-xs uppercase tracking-wider text-ink-soft">
              <tr>
                <th className="p-4">Event</th>
                <th className="p-4">When</th>
                <th className="p-4">Price</th>
                <th className="p-4">Seats</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((event) => (
                <EventRow key={event.id} event={event} onEdit={() => setEditing({ mode: 'edit', event })}
                  onChanged={refresh} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function EventRow({ event, onEdit, onChanged }: { event: Event; onEdit: () => void; onChanged: () => void }) {
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const [seats, setSeats] = useState('')
  const remove = useMutation<unknown, ApiError>({
    mutationFn: () => deleteEvent(event.id),
    onSuccess: onChanged,
    onSettled: () => setConfirmingDelete(false),
  })
  const add = useMutation<unknown, ApiError>({
    mutationFn: () => addSeats(event.id, Number(seats)),
    onSuccess: () => {
      setSeats('')
      onChanged()
    },
  })
  const seatsValid = /^[1-9]\d*$/.test(seats)
  const error = remove.error ?? add.error

  return (
    <tr className="border-b border-line align-top last:border-0">
      <td className="p-4">
        <p className="font-semibold">{event.name}</p>
        <p className="text-xs text-ink-soft">{event.code} · {event.venue}</p>
        {error && <div className="mt-2"><Alert>{error.message}</Alert></div>}
      </td>
      <td className="p-4 whitespace-nowrap">{formatDateTime(event.starts_at)}</td>
      <td className="p-4 whitespace-nowrap">{formatPrice(event.ticket_price)}</td>
      <td className="p-4">
        <p className="font-semibold">{event.seats_available}</p>
        <div className="mt-2 flex gap-1">
          <input
            type="number"
            min={1}
            step={1}
            aria-label={`Number of seats to add to ${event.name}`}
            value={seats}
            onChange={(e) => setSeats(e.target.value)}
            className="w-20 rounded-lg border border-line px-2 py-1"
          />
          <Button variant="ghost" className="px-3 py-1" disabled={!seatsValid || add.isPending}
            onClick={() => add.mutate()}>
            Add seats
          </Button>
        </div>
      </td>
      <td className="p-4">
        <div className="flex flex-wrap justify-end gap-2">
          {confirmingDelete ? (
            <>
              <Button variant="danger" className="px-3 py-1.5" disabled={remove.isPending} onClick={() => remove.mutate()}>
                Yes, delete
              </Button>
              <Button variant="ghost" className="px-3 py-1.5" onClick={() => setConfirmingDelete(false)}>
                Keep
              </Button>
            </>
          ) : (
            <>
              <Button variant="ghost" className="px-3 py-1.5" onClick={onEdit}>Edit</Button>
              <Button variant="danger" className="px-3 py-1.5" onClick={() => setConfirmingDelete(true)}>
                Delete
              </Button>
            </>
          )}
        </div>
      </td>
    </tr>
  )
}
