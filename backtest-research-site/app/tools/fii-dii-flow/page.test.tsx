import { render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, afterEach } from 'vitest'
import FiiDiiFlowPage from './page'

function mockFetchWith(rows: unknown[]) {
  global.fetch = vi.fn().mockResolvedValue({
    json: () => Promise.resolve(rows),
  }) as unknown as typeof fetch
}

function dateDaysAgo(n: number): string {
  const d = new Date()
  d.setDate(d.getDate() - n)
  return d.toISOString().slice(0, 10)
}

const BASE_ROW = {
  DII_net_index_fut_contracts: 14047,
  FII_net_index_fut_contracts: -82750,
  DII_daily_change_contracts: -4314,
  FII_daily_change_contracts: 1953,
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('FiiDiiFlowPage', () => {
  it('renders the latest FII and DII figures once data loads', async () => {
    mockFetchWith([{ ...BASE_ROW, date: dateDaysAgo(0) }])
    render(<FiiDiiFlowPage />)
    await waitFor(() => expect(screen.getByText(/-82,750 contracts/)).toBeInTheDocument())
    expect(screen.getByText(/14,047 contracts/)).toBeInTheDocument()
  })

  it('shows no staleness warning when the latest row is from today', async () => {
    mockFetchWith([{ ...BASE_ROW, date: dateDaysAgo(0) }])
    render(<FiiDiiFlowPage />)
    await waitFor(() => expect(screen.getByText(/contracts/)).toBeInTheDocument())
    expect(screen.queryByText(/data is \d+ days old/i)).not.toBeInTheDocument()
  })

  it('shows no staleness warning over a 3-day weekend gap', async () => {
    mockFetchWith([{ ...BASE_ROW, date: dateDaysAgo(3) }])
    render(<FiiDiiFlowPage />)
    await waitFor(() => expect(screen.getByText(/contracts/)).toBeInTheDocument())
    expect(screen.queryByText(/data is \d+ days old/i)).not.toBeInTheDocument()
  })

  it('shows a staleness warning when the latest row is 4+ days old', async () => {
    mockFetchWith([{ ...BASE_ROW, date: dateDaysAgo(5) }])
    render(<FiiDiiFlowPage />)
    await waitFor(() => expect(screen.getByText(/data is \d+ days old/i)).toBeInTheDocument())
    expect(screen.getByText(/puller script may have stopped running/i)).toBeInTheDocument()
  })

  it('always shows the derivatives-not-cash disclaimer', async () => {
    mockFetchWith([{ ...BASE_ROW, date: dateDaysAgo(0) }])
    render(<FiiDiiFlowPage />)
    expect(screen.getByText(/This is derivatives positioning, not the cash-market buy\/sell figure/i)).toBeInTheDocument()
  })

  it('does not crash before data has loaded (no latest row yet)', () => {
    mockFetchWith([])
    expect(() => render(<FiiDiiFlowPage />)).not.toThrow()
  })

  it('fetches from the static JSON file', () => {
    mockFetchWith([])
    render(<FiiDiiFlowPage />)
    expect(global.fetch).toHaveBeenCalledWith('/fii-dii-flow.json')
  })
})
