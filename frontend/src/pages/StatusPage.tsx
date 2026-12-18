import { Link } from 'react-router-dom'

type Props = { code: '403' | '404'; title: string; line: string }

/** A full page for "you can't come in here" and "there's nothing here". */
export function StatusPage({ code, title, line }: Props) {
  return (
    <section className="mx-auto max-w-lg py-16 text-center">
      <p className="font-display text-8xl font-bold tabular-nums text-rose">{code}</p>
      <h1 className="mt-2 text-3xl font-bold">{title}</h1>
      <p className="mt-3 text-ink-soft">{line}</p>
      <Link to="/" className="mt-8 inline-flex min-h-11 items-center rounded-full bg-ink px-6 py-3 font-semibold text-paper">
        Go home
      </Link>
    </section>
  )
}

export const ForbiddenPage = () => (
  <StatusPage code="403" title="Forbidden" line="Your account doesn't have access to this page. If you think it should, ask an admin." />
)

export const NotFoundPage = () => (
  <StatusPage code="404" title="Not found" line="This page doesn't exist, or it was removed." />
)
