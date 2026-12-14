import { render, screen } from '@testing-library/react'
import { describe, it, expect, afterEach, vi } from 'vitest'
import PricingPage from './page'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.resetModules()
})

describe('PricingPage', () => {
  it('renders the single ₹699/month tier', () => {
    render(<PricingPage />)
    expect(screen.getByText('₹699')).toBeInTheDocument()
    expect(screen.getByText('per month')).toBeInTheDocument()
  })

  it('links the subscribe button to TradePlatform, not a local checkout', () => {
    render(<PricingPage />)
    const link = screen.getByText(/Subscribe on TradePlatform/i).closest('a')
    expect(link).toHaveAttribute('href', expect.stringContaining('/pricing'))
    expect(link?.getAttribute('href')).not.toContain('razorpay')
  })

  it('defaults the TradePlatform URL to localhost:5173 when the env var is unset', async () => {
    vi.stubEnv('NEXT_PUBLIC_TRADEPLATFORM_URL', undefined)
    vi.resetModules()
    const { default: FreshPricingPage } = await import('./page')
    render(<FreshPricingPage />)
    const link = screen.getByText(/Subscribe on TradePlatform/i).closest('a')
    expect(link).toHaveAttribute('href', 'http://localhost:5173/pricing')
  })

  it('respects NEXT_PUBLIC_TRADEPLATFORM_URL when set', async () => {
    vi.stubEnv('NEXT_PUBLIC_TRADEPLATFORM_URL', 'https://app.example.com')
    vi.resetModules()
    const { default: FreshPricingPage } = await import('./page')
    render(<FreshPricingPage />)
    const link = screen.getByText(/Subscribe on TradePlatform/i).closest('a')
    expect(link).toHaveAttribute('href', 'https://app.example.com/pricing')
  })

  it('states plainly this is not investment advice', () => {
    render(<PricingPage />)
    expect(screen.getByText(/Educational and analytical content only\. Not investment advice\./i)).toBeInTheDocument()
  })

  it('renders all four FAQ questions', () => {
    render(<PricingPage />)
    expect(screen.getByText('Is this investment advice?')).toBeInTheDocument()
    expect(screen.getByText('Do you execute trades or hold my money?')).toBeInTheDocument()
    expect(screen.getByText('Can I cancel anytime?')).toBeInTheDocument()
    expect(screen.getByText('Why do you publish rejected strategies?')).toBeInTheDocument()
  })

  it('renders the Free vs Subscriber feature comparison table with 8 rows', () => {
    render(<PricingPage />)
    expect(screen.getByText('Full methodology & caveats on every report')).toBeInTheDocument()
    expect(screen.getByText('Downloadable Excel trade ledger')).toBeInTheDocument()
    const table = screen.getByRole('table')
    expect(table.querySelectorAll('tbody tr')).toHaveLength(8)
  })

  it('marks free-tier-only rows correctly (not every row available to Subscriber marked the same as Free)', () => {
    render(<PricingPage />)
    const row = screen.getByText('Full methodology & caveats on every report').closest('tr')!
    const cells = row.querySelectorAll('td')
    // Free column (index 1) should show the "—" dash, Subscriber (index 2) the checkmark
    expect(cells[1].textContent).toBe('—')
    expect(cells[2].textContent).toBe('✓')
  })

  it('links to the disclaimer page', () => {
    render(<PricingPage />)
    const link = screen.getByText('Full disclaimer')
    expect(link.closest('a')).toHaveAttribute('href', '/disclaimer')
  })
})
