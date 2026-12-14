import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import RetiredOrderPanel from './RetiredOrderPanel'

describe('RetiredOrderPanel', () => {
  it('shows the retirement notice mentioning the given symbol', () => {
    render(<RetiredOrderPanel symbol="NIFTY" />)
    expect(screen.getByText(/Order placement for NIFTY has moved to TradePlatform/i)).toBeInTheDocument()
  })

  it('mentions TradePlatform and the 8-broker coverage in the explanation', () => {
    render(<RetiredOrderPanel symbol="RELIANCE" />)
    expect(screen.getByText(/more complete order-placement/i)).toBeInTheDocument()
    expect(screen.getByText(/8 brokers/i)).toBeInTheDocument()
  })

  it('updates the displayed symbol when the prop changes', () => {
    const { rerender } = render(<RetiredOrderPanel symbol="NIFTY" />)
    expect(screen.getByText(/for NIFTY/i)).toBeInTheDocument()
    rerender(<RetiredOrderPanel symbol="BANKNIFTY" />)
    expect(screen.getByText(/for BANKNIFTY/i)).toBeInTheDocument()
    expect(screen.queryByText(/for NIFTY/i)).not.toBeInTheDocument()
  })

  it('does not render any order-entry form controls (truly retired, not a disabled form)', () => {
    render(<RetiredOrderPanel symbol="NIFTY" />)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  })
})
