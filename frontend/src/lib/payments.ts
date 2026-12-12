import { verifyPayment } from '../api/bookings'
import type { Booking, Payment } from '../api/types'
import { openCheckout } from './razorpay'

/** Thrown when the customer closes Checkout without paying. The hold stays until it expires. */
export class CheckoutClosed extends Error {}

/** Take payment for a held booking and confirm it with the server. */
export async function payForBooking(bookingId: string, payment: Payment, description: string): Promise<Booking> {
  let result
  try {
    result = await openCheckout({
      key: payment.key_id,
      order_id: payment.order_id,
      amount: payment.amount_paise,
      currency: payment.currency,
      name: 'Sanchara',
      description,
    })
  } catch {
    throw new CheckoutClosed('Payment not finished.')
  }
  return verifyPayment(bookingId, result)
}
