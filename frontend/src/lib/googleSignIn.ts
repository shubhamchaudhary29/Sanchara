/** Loads Google Identity Services (the "Sign in with Google" script) once, on demand. */

export type GoogleAccounts = {
  accounts: {
    id: {
      initialize: (options: { client_id: string; callback: (response: { credential: string }) => void }) => void
      renderButton: (parent: HTMLElement, options: Record<string, unknown>) => void
    }
  }
}

const SRC = 'https://accounts.google.com/gsi/client'
let loading: Promise<GoogleAccounts> | null = null

export function loadGoogle(): Promise<GoogleAccounts> {
  loading ??= new Promise<GoogleAccounts>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SRC
    script.async = true
    script.onload = () => resolve((window as unknown as { google: GoogleAccounts }).google)
    script.onerror = () => {
      loading = null
      reject(new Error("Couldn't load Google sign-in."))
    }
    document.head.appendChild(script)
  })
  return loading
}
