import { describe, expect, it } from 'vitest'
import { formatPrice, seatsLabel } from './format'

describe('formatting', () => {
  it('shows prices in rupees with Indian digit grouping', () => {
    expect(formatPrice('2500.00')).toBe('₹2,500')
    expect(formatPrice('125000.50')).toBe('₹1,25,000.50')
  })

  it('describes seat availability in words', () => {
    expect(seatsLabel(0)).toBe('Sold out')
    expect(seatsLabel(1)).toBe('Only 1 seat left')
    expect(seatsLabel(7)).toBe('Only 7 seats left')
    expect(seatsLabel(240)).toBe('240 seats left')
  })
})
