import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api'
import type { Category, Vendor } from '../../api/types'
import { applyAsVendor, fetchMyVendor } from '../../api/vendors'
import { Alert, Button, Field } from '../../components/ui'
import { CATEGORIES } from '../../lib/categories'

export default function SellPage() {
  const query = useQuery({ queryKey: ['vendor-me'], queryFn: fetchMyVendor })

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-4xl font-bold">Sell on Sanchara</h1>
        <p className="mt-1 text-ink-soft">Run a cinema, a bus service or a travel desk? List your shows and trips here.</p>
      </div>
      {query.isPending ? (
        <div className="h-48 animate-pulse rounded-3xl bg-line/60" aria-busy="true" />
      ) : query.isError ? (
        <div className="space-y-3">
          <Alert>{query.error.message}</Alert>
          <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : (
        <VendorState vendor={query.data} />
      )}
    </div>
  )
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3 rounded-3xl bg-card p-6 ring-1 ring-line">
      <h2 className="text-2xl font-bold">{title}</h2>
      {children}
    </section>
  )
}

function VendorState({ vendor }: { vendor: Vendor | null }) {
  if (!vendor) return <ApplicationForm />
  switch (vendor.status) {
    case 'pending':
      return (
        <Panel title="Application received">
          <p>We're checking <strong>{vendor.business_name}</strong>. You'll be able to list once an admin verifies you.</p>
        </Panel>
      )
    case 'verified':
      return (
        <Panel title="You're verified">
          <p><strong>{vendor.business_name}</strong> can list and sell.</p>
          <Link to="/vendor" className="inline-block rounded-full bg-saffron px-6 py-3 font-semibold text-white hover:bg-saffron-dark">
            Open your dashboard
          </Link>
        </Panel>
      )
    case 'suspended':
      return (
        <Panel title="Your account is suspended">
          {vendor.status_reason && <p>{vendor.status_reason}</p>}
          <p className="text-ink-soft">Your listings are hidden until an admin reinstates you. Existing bookings stay valid.</p>
        </Panel>
      )
    case 'rejected':
      return (
        <div className="space-y-4">
          <Panel title="Your application was not approved">
            {vendor.status_reason && <p>{vendor.status_reason}</p>}
            <p className="text-ink-soft">Fix what's needed and apply again.</p>
          </Panel>
          <ApplicationForm previous={vendor} />
        </div>
      )
  }
}

function ApplicationForm({ previous }: { previous?: Vendor }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(previous?.business_name ?? '')
  const [phone, setPhone] = useState(previous?.contact_phone ?? '')
  const [categories, setCategories] = useState<Category[]>(previous?.categories ?? [])

  const apply = useMutation<Vendor, Error>({
    mutationFn: () => applyAsVendor({ business_name: name.trim(), contact_phone: phone.trim(), categories }),
    onSuccess: (vendor) => queryClient.setQueryData(['vendor-me'], vendor),
  })
  const fieldErrors = apply.error instanceof ApiError ? apply.error.fieldErrors() : {}

  const toggle = (c: Category) =>
    setCategories((list) => (list.includes(c) ? list.filter((x) => x !== c) : [...list, c]))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    apply.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-5 rounded-3xl bg-card p-6 ring-1 ring-line" noValidate>
      <Field id="business_name" label="Business name" value={name} onChange={(e) => setName(e.target.value)}
        error={fieldErrors.business_name} required />
      <Field id="contact_phone" label="Contact phone" type="tel" value={phone} onChange={(e) => setPhone(e.target.value)}
        error={fieldErrors.contact_phone} required />
      <fieldset className="space-y-2">
        <legend className="text-sm font-semibold">What will you sell?</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {CATEGORIES.map((c) => (
            <label key={c.key} className={`flex cursor-pointer items-center gap-2 rounded-2xl px-4 py-3 font-semibold ring-1 focus-within:outline-2 focus-within:outline-saffron ${
              categories.includes(c.key) ? 'bg-ink text-paper ring-ink' : 'ring-line'
            }`}>
              <input type="checkbox" checked={categories.includes(c.key)} onChange={() => toggle(c.key)} className="sr-only" />
              {c.label}
            </label>
          ))}
        </div>
        {fieldErrors.categories && <p className="text-sm text-rose">{fieldErrors.categories}</p>}
      </fieldset>
      {apply.isError && !Object.keys(fieldErrors).length && <Alert>{apply.error.message}</Alert>}
      <Button type="submit" className="w-full !py-3.5 text-base" disabled={apply.isPending || !categories.length}>
        {apply.isPending ? 'Sending…' : previous ? 'Apply again' : 'Apply to sell'}
      </Button>
    </form>
  )
}
