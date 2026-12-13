import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { Vendor } from '../../api/types'
import { createListing, fetchMyListings, fetchMyVendor, fetchSales } from '../../api/vendors'
import EventForm from '../../components/EventForm'
import { Alert, Button } from '../../components/ui'
import { categoryLabel, formatDateTime, formatPrice } from '../../lib/format'
import { ForbiddenPage } from '../StatusPage'

/** Only vendors get in: verified ones sell, suspended ones can still see their sales. */
export default function VendorDashboard() {
  const me = useQuery({ queryKey: ['vendor-me'], queryFn: fetchMyVendor })

  if (me.isPending) return <div className="h-48 animate-pulse rounded-3xl bg-line/60" aria-busy="true" />
  if (me.isError) {
    return (
      <div className="space-y-3">
        <Alert>{me.error.message}</Alert>
        <Button variant="ghost" onClick={() => me.refetch()}>Try again</Button>
      </div>
    )
  }
  const vendor = me.data
  if (!vendor || (vendor.status !== 'verified' && vendor.status !== 'suspended')) return <ForbiddenPage />
  return <Dashboard vendor={vendor} />
}

function Dashboard({ vendor }: { vendor: Vendor }) {
  const queryClient = useQueryClient()
  const selling = vendor.status === 'verified'
  const sales = useQuery({ queryKey: ['vendor-sales'], queryFn: fetchSales })
  const listings = useQuery({ queryKey: ['vendor-listings'], queryFn: fetchMyListings, enabled: selling })
  const [creating, setCreating] = useState(false)

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold tracking-wider text-ink-soft uppercase">Vendor dashboard</p>
          <h1 className="text-4xl font-bold">{vendor.business_name}</h1>
          <p className="text-ink-soft">Sells {vendor.categories.map((c) => categoryLabel[c].toLowerCase() + 's').join(', ')}</p>
        </div>
        {selling && !creating && <Button className="!px-7 !py-3.5 text-base" onClick={() => setCreating(true)}>New listing</Button>}
      </div>

      {!selling && (
        <Alert>
          Your account is suspended{vendor.status_reason ? `: ${vendor.status_reason}` : ''}. Your listings are hidden; you can still see your sales.
        </Alert>
      )}

      {creating && (
        <EventForm
          categories={vendor.categories}
          onCancel={() => setCreating(false)}
          onSubmit={async (input) => {
            await createListing(input)
            setCreating(false)
            queryClient.invalidateQueries({ queryKey: ['vendor-listings'] })
            queryClient.invalidateQueries({ queryKey: ['vendor-sales'] })
          }}
        />
      )}

      {sales.isPending ? (
        <div className="h-24 animate-pulse rounded-3xl bg-line/60" aria-busy="true" aria-label="Loading sales" />
      ) : sales.isError ? (
        <Alert>{sales.error.message}</Alert>
      ) : (
        <>
          <section aria-labelledby="sales-title" className="space-y-4">
            <h2 id="sales-title" className="text-2xl font-bold">Sales</h2>
            <dl className="grid grid-cols-3 gap-3">
              {[
                ['Revenue', formatPrice(sales.data.totals.revenue)],
                ['Tickets sold', String(sales.data.totals.tickets)],
                ['Bookings', String(sales.data.totals.bookings)],
              ].map(([label, value]) => (
                <div key={label} className="rounded-3xl bg-card p-5 ring-1 ring-line">
                  <dt className="text-sm text-ink-soft">{label}</dt>
                  <dd className="font-display text-3xl font-bold tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          </section>
          {sales.data.items.length > 0 && (
            <div className="overflow-x-auto rounded-3xl bg-card ring-1 ring-line">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Sales by listing</caption>
                <thead className="text-ink-soft">
                  <tr><th className="p-4">Listing</th><th className="p-4">When</th><th className="p-4 text-right">Tickets</th><th className="p-4 text-right">Revenue</th></tr>
                </thead>
                <tbody className="tabular-nums">
                  {sales.data.items.map((row) => (
                    <tr key={row.listing_id} className="border-t border-line">
                      <td className="p-4 font-semibold">{row.name}{row.deleted && <span className="ml-2 font-normal text-ink-soft">(removed)</span>}</td>
                      <td className="p-4">{formatDateTime(row.starts_at)}</td>
                      <td className="p-4 text-right">{row.tickets}</td>
                      <td className="p-4 text-right">{formatPrice(row.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {selling && (
        <section aria-labelledby="listings-title" className="space-y-4">
          <h2 id="listings-title" className="text-2xl font-bold">Your listings</h2>
          {listings.isPending ? (
            <div className="h-24 animate-pulse rounded-3xl bg-line/60" />
          ) : listings.isError ? (
            <Alert>{listings.error.message}</Alert>
          ) : listings.data.items.length === 0 ? (
            <p className="rounded-3xl border border-dashed border-line p-8 text-center text-ink-soft">Nothing listed yet. Add your first show or trip.</p>
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {listings.data.items.map((e) => (
                <li key={e.id} className="rounded-3xl bg-card p-5 ring-1 ring-line">
                  <p className="text-xs font-semibold tracking-wider text-ink-soft uppercase">{categoryLabel[e.category]} · {e.code}</p>
                  <p className="text-lg font-bold">{e.name}</p>
                  <p className="text-sm text-ink-soft">{e.venue} · {formatDateTime(e.starts_at)}</p>
                  <p className="mt-1 text-sm">{formatPrice(e.ticket_price)} · {e.seats_available} seats left</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
