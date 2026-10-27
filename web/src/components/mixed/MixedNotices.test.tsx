import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MixedNotices } from './MixedNotices.tsx'
import { ApiError } from '../../lib/api.ts'

afterEach(cleanup)

describe('MixedNotices — no error', () => {
  it('renders nothing', () => {
    const { container } = render(<MixedNotices error={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('MixedNotices — over-cap 422 at ["body","skus"] (§8.1, §9.1)', () => {
  it('shows the SKUs-over-cap message from the detail entry matching the skus loc', () => {
    const error = new ApiError(
      422,
      { detail: [{ loc: ['body', 'skus'], msg: 'Value error, This order has 200 SKUs (limit 150).' }] },
      'This order has 200 SKUs (limit 150).',
    )
    render(<MixedNotices error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent('This order has 200 SKUs (limit 150).')
  })

  it('shows the cases-over-cap message', () => {
    const error = new ApiError(
      422,
      { detail: [{ loc: ['body', 'skus'], msg: 'This order has 25000 cases (limit 20000).' }] },
      'This order has 25000 cases (limit 20000).',
    )
    render(<MixedNotices error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent('This order has 25000 cases (limit 20000).')
  })

  it('shows the pallets-over-cap message with the "build the rest as a second order" tail', () => {
    const error = new ApiError(
      422,
      { detail: [{ loc: ['body', 'skus'], msg: 'needs at least 2500 pallets (limit 2000). Remove rows or reduce quantities and build the rest as a second order.' }] },
      'needs at least 2500 pallets (limit 2000). Remove rows or reduce quantities and build the rest as a second order.',
    )
    render(<MixedNotices error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Remove rows or reduce quantities and build the rest as a second order.')
  })

  it('shows every matching detail entry when more than one cap fails at once', () => {
    const error = new ApiError(
      422,
      {
        detail: [
          { loc: ['body', 'skus'], msg: 'This order has 200 SKUs (limit 150).' },
          { loc: ['body', 'skus'], msg: 'This order has 25000 cases (limit 20000).' },
        ],
      },
      'This order has 200 SKUs (limit 150).',
    )
    render(<MixedNotices error={error} />)
    expect(screen.getAllByRole('alert')).toHaveLength(2)
  })
})

describe('MixedNotices — a non-skus-loc or non-422 error', () => {
  it('falls back to a generic "Couldn\'t calculate" message', () => {
    const error = new ApiError(500, null, 'solver crashed')
    render(<MixedNotices error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: solver crashed")
  })

  it('falls back to generic for a 422 on a different field', () => {
    const error = new ApiError(422, { detail: [{ loc: ['body', 'pallet', 'length_mm'], msg: 'too small' }] }, 'too small')
    render(<MixedNotices error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: too small")
  })
})
