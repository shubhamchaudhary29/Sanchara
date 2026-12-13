import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { type AdminVendor, type VendorAction, fetchAdminVendors, reviewVendor } from '../../api/admin'
import type { VendorStatus } from '../../api/types'
import { Alert, Button } from '../../components/ui'
import { categoryLabel, formatDateTime } from '../../lib/format'

const STATUSES: [VendorStatus, string][] = [
  ['pending', 'Pending'],
  ['verified', 'Verified'],
  ['suspended', 'Suspended'],
  ['rejected', 'Rejected'],
]

/** The moves each status allows (matches the server's transitions). */
const ACTIONS: Record<VendorStatus, VendorAction[]> = {
  pending: ['verify', 'reject'],
  verified: ['suspend'],
  suspended: ['reinstate'],
  rejected: [],
}
const NEEDS_REASON: VendorAction[] = ['reject', 'suspend']
const LABEL: Record<VendorAction, string> = { verify: 'Verify', reject: 'Reject', suspend: 'Suspend', reinstate: 'Reinstate' }

export default function VendorsTab() {
  const [status, setStatus] = useState<VendorStatus>('pending')
  const query = useQuery({ queryKey: ['admin-vendors', status], queryFn: () => fetchAdminVendors(status) })

  return (
    <div className="space-y-5">
      <div role="group" aria-label="Status" className="flex flex-wrap gap-2">
        {STATUSES.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={status === key} onClick={() => setStatus(key)}
            className={`rounded-full px-4 py-2 text-sm font-semibold ${status === key ? 'bg-ink text-paper' : 'ring-1 ring-line hover:ring-ink-soft'}`}>
            {label}
          </button>
        ))}
      </div>
      {query.isPending ? (
        <div className="h-32 animate-pulse rounded-3xl bg-line/60" aria-busy="true" />
      ) : query.isError ? (
        <div className="space-y-3">
          <Alert>{query.error.message}</Alert>
          <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : query.data.items.length === 0 ? (
        <p className="rounded-3xl border border-dashed border-line p-8 text-center text-ink-soft">No {status} vendors.</p>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {query.data.items.map((v) => <VendorCard key={v.id} vendor={v} />)}
        </div>
      )}
    </div>
  )
}

function VendorCard({ vendor }: { vendor: AdminVendor }) {
  const queryClient = useQueryClient()
  const [asking, setAsking] = useState<VendorAction | null>(null)
  const [reason, setReason] = useState('')
  const review = useMutation<AdminVendor, Error, VendorAction>({
    mutationFn: (action) => reviewVendor(vendor.id, action, NEEDS_REASON.includes(action) ? reason.trim() : undefined),
    onSuccess: () => {
      setAsking(null)
      setReason('')
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['admin-vendors'] }),
  })
  const titleId = `vendor-${vendor.id}`

  return (
    <article aria-labelledby={titleId} className="space-y-3 rounded-3xl bg-card p-5 ring-1 ring-line">
      <div>
        <h2 id={titleId} className="text-xl font-bold">{vendor.business_name}</h2>
        <p className="text-sm text-ink-soft">Sells {vendor.categories.map((c) => categoryLabel[c]).join(', ')} · applied {formatDateTime(vendor.created_at)}</p>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-ink-soft">Name</dt><dd>{vendor.user_name}</dd>
        <dt className="text-ink-soft">Email</dt><dd>{vendor.user_email}</dd>
        <dt className="text-ink-soft">Phone</dt><dd>{vendor.contact_phone}</dd>
        {vendor.status_reason && (<><dt className="text-ink-soft">Reason</dt><dd>{vendor.status_reason}</dd></>)}
      </dl>
      {review.isError && <Alert>{review.error.message}</Alert>}
      {asking ? (
        <div className="space-y-2">
          <label className="block space-y-1">
            <span className="text-sm font-semibold">Reason (the vendor will see this)</span>
            <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={500}
              className="w-full rounded-xl border border-line bg-card px-3 py-2 outline-none focus:border-saffron" />
          </label>
          <div className="flex gap-2">
            <Button variant="danger" disabled={!reason.trim() || review.isPending} onClick={() => review.mutate(asking)}>
              Confirm {LABEL[asking].toLowerCase()}
            </Button>
            <Button variant="ghost" onClick={() => setAsking(null)} disabled={review.isPending}>Back</Button>
          </div>
        </div>
      ) : (
        ACTIONS[vendor.status].length > 0 && (
          <div className="flex gap-2">
            {ACTIONS[vendor.status].map((action) => (
              <Button key={action} variant={NEEDS_REASON.includes(action) ? 'danger' : 'primary'} disabled={review.isPending}
                onClick={() => (NEEDS_REASON.includes(action) ? setAsking(action) : review.mutate(action))}>
                {LABEL[action]}
              </Button>
            ))}
          </div>
        )
      )}
    </article>
  )
}
