import type { CheckoutResult } from '../api/bookings'

/** What Razorpay Checkout needs. Amount is in paise, straight from the server. */
export type CheckoutOptions = {
  key: string
  order_id: string
  amount: number
  currency: string
  name: string
  description: string
}

type RazorpayInstance = { open: () => void }
type RazorpayConstructor = new (options: Record<string, unknown>) => RazorpayInstance
declare global {
  interface Window {
    Razorpay?: RazorpayConstructor
  }
}

const SCRIPT = 'https://checkout.razorpay.com/v1/checkout.js'
let loading: Promise<RazorpayConstructor> | null = null

function loadRazorpay(): Promise<RazorpayConstructor> {
  if (window.Razorpay) return Promise.resolve(window.Razorpay)
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT
    script.onload = () => (window.Razorpay ? resolve(window.Razorpay) : reject(new Error('Razorpay failed to load')))
    script.onerror = () => {
      loading = null
      reject(new Error("Couldn't load Razorpay. Check your connection and try again."))
    }
    document.body.appendChild(script)
  })
  return loading
}

/** Opens Razorpay Checkout. Resolves with the signed result, rejects if the customer closes it. */
export async function openCheckout(options: CheckoutOptions): Promise<CheckoutResult> {
  const Razorpay = await loadRazorpay()
  return new Promise((resolve, reject) => {
    new Razorpay({
      ...options,
      handler: (result: CheckoutResult) => resolve(result),
      modal: { ondismiss: () => reject(new Error('Checkout closed')) },
      theme: { color: '#17142a' },
    }).open()
  })
}
