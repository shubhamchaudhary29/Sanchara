import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'

export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'ghost' | 'danger' }) {
  const styles = {
    primary: 'bg-saffron text-white hover:bg-saffron-dark disabled:bg-saffron/50',
    ghost: 'border border-line bg-card text-ink hover:border-ink-soft disabled:text-ink-soft/50',
    danger: 'border border-rose/30 bg-card text-rose hover:bg-rose hover:text-white disabled:opacity-50',
  }[variant]
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed ${styles} ${className}`}
      {...props}
    />
  )
}

export function Field({
  label,
  error,
  id,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; id: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-ink">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? 'true' : 'false'}
        aria-describedby={error ? `${id}-error` : undefined}
        className={`w-full rounded-xl border bg-card px-4 py-2.5 text-base outline-none transition focus:ring-2 focus:ring-saffron/40 ${
          error ? 'border-rose' : 'border-line focus:border-saffron'
        }`}
        {...props}
      />
      {error && (
        <p id={`${id}-error`} className="text-sm text-rose">
          {error}
        </p>
      )}
    </div>
  )
}

export function Alert({ tone = 'error', children }: { tone?: 'error' | 'success'; children: ReactNode }) {
  const styles = tone === 'error' ? 'border-rose/30 bg-rose/5 text-rose' : 'border-mint/30 bg-mint/5 text-mint'
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`rounded-xl border px-4 py-3 text-sm ${styles}`}>
      {children}
    </div>
  )
}

export function AuthCard({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="mx-auto mt-10 max-w-md rounded-3xl border border-line bg-card p-8 shadow-[0_20px_60px_-30px_rgba(23,20,42,0.35)]">
      <h1 className="text-3xl font-bold">{title}</h1>
      <p className="mt-1 text-ink-soft">{subtitle}</p>
      <div className="mt-6">{children}</div>
    </div>
  )
}
