import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { UnplaceableBanner } from './UnplaceableBanner.tsx'
import type { MixedSku, UnplaceableEntry } from '../../lib/mixedSchema.ts'
import { MIXED_FIXTURE_REQUEST } from '../../test/mixedFixtures.ts'

afterEach(cleanup)

const pallet = MIXED_FIXTURE_REQUEST.pallet // GMA 1219.2 x 1016 x 150 mm, 25 kg
const constraints = MIXED_FIXTURE_REQUEST.constraints // max_load_height_mm 1524, max_gross_weight_kg 1500

function sku(overrides: Partial<MixedSku>): MixedSku {
  return {
    sku_id: 'K',
    name: null,
    length_mm: 400,
    width_mm: 300,
    height_mm: 250,
    weight_kg: 10,
    qty: 60,
    allowed_upright: ['H'],
    max_load_on_top_kg: null,
    top_only: false,
    ...overrides,
  }
}

describe('UnplaceableBanner — empty', () => {
  it('renders nothing when there is nothing unplaceable', () => {
    const { container } = render(<UnplaceableBanner unplaceable={[]} skus={[]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('UnplaceableBanner — TOO_TALL (§8.1 example)', () => {
  it('matches the §8.1 sentence verbatim, with the cases-not-placed count', () => {
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 60, reason: 'TOO_TALL', detail: 'irrelevant to the web render' }
    const skuK = sku({ height_mm: 1500, allowed_upright: ['H'] })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    // allowed load height = 1524 - 150 = 1374
    expect(screen.getByText(/SKU K is 1,500 mm tall in its allowed orientations; the pallet allows 1,374 mm of load\./)).toBeInTheDocument()
    expect(screen.getByText(/60 cases not placed\./)).toBeInTheDocument()
  })

  it('picks the smallest vertical dim among allowed uprights (the best chance that still fails)', () => {
    // H -> height 2000 (fails), W -> width 1600 (also fails, but smaller) — shows 1,600.
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 5, reason: 'TOO_TALL', detail: 'x' }
    const skuK = sku({ height_mm: 2000, width_mm: 1600, length_mm: 300, allowed_upright: ['H', 'W'] })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(screen.getByText(/SKU K is 1,600 mm tall/)).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — FOOTPRINT_TOO_LARGE (§8.1 example)', () => {
  it('matches the §8.1 sentence verbatim', () => {
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 3, reason: 'FOOTPRINT_TOO_LARGE', detail: 'x' }
    const skuK = sku({ length_mm: 1300, width_mm: 1100, height_mm: 200, allowed_upright: ['H'] })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(screen.getByText(/SKU K is 1,300 × 1,100 mm; the pallet deck is 1,219 × 1,016 mm and mixed pallets don't overhang\./)).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — TOO_HEAVY (§8.1 example)', () => {
  it('matches the §8.1 sentence verbatim', () => {
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 1, reason: 'TOO_HEAVY', detail: 'x' }
    const skuK = sku({ weight_kg: 1600 })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    // allowed load weight = 1500 - 25 = 1475
    expect(screen.getByText(/One case of SKU K weighs 1,600 kg; the pallet allows 1,475 kg of load\./)).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — FOOTPRINT_TOO_FINE (R11)', () => {
  it('always names the shared MAX_CASES_PER_LAYER cap, never a per-SKU estimate', () => {
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 2000, reason: 'FOOTPRINT_TOO_FINE', detail: 'x' }
    // Even though a naive grid estimate for this 50x50 footprint on a 1219.2x1016 deck would be
    // 480, R11 says the sentence must say "more than 1,200" regardless of the SKU's own dims.
    const skuK = sku({ length_mm: 50, width_mm: 50, height_mm: 50, allowed_upright: ['H'] })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(
      screen.getByText(/SKU K is very small for this pallet \(more than 1,200 would fit in one layer\)\. Pack it into a larger case first — the Case design tool can size one\./),
    ).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — imperial units', () => {
  it('converts TOO_HEAVY numbers to pounds', () => {
    const entry: UnplaceableEntry = { sku_id: 'K', qty: 1, reason: 'TOO_HEAVY', detail: 'x' }
    const skuK = sku({ weight_kg: 1600 })
    render(<UnplaceableBanner unplaceable={[entry]} skus={[skuK]} pallet={pallet} constraints={constraints} unitSystem="imperial" />)
    expect(screen.getByText(/weighs 3,527 lb; the pallet allows 3,252 lb of load\./)).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — stale SKU no longer in the grid (R11)', () => {
  it('still renders the entry, falling back to "SKU K can\'t be placed on this pallet (REASON)."', () => {
    const entry: UnplaceableEntry = { sku_id: 'GONE', qty: 7, reason: 'FOOTPRINT_TOO_FINE', detail: 'x' }
    render(<UnplaceableBanner unplaceable={[entry]} skus={[]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(screen.getByText(/SKU GONE can't be placed on this pallet \(FOOTPRINT_TOO_FINE\)\./)).toBeInTheDocument()
    expect(screen.getByText(/7 cases not placed\./)).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(1)
  })

  it('uses the result\'s own reason code for a different reason too', () => {
    const entry: UnplaceableEntry = { sku_id: 'GONE2', qty: 1, reason: 'TOO_TALL', detail: 'x' }
    render(<UnplaceableBanner unplaceable={[entry]} skus={[]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(screen.getByText(/SKU GONE2 can't be placed on this pallet \(TOO_TALL\)\./)).toBeInTheDocument()
  })
})

describe('UnplaceableBanner — multiple entries, input order', () => {
  it('renders one item per unplaceable entry', () => {
    const entries: UnplaceableEntry[] = [
      { sku_id: 'K', qty: 5, reason: 'TOO_HEAVY', detail: 'x' },
      { sku_id: 'J', qty: 2, reason: 'TOO_TALL', detail: 'x' },
    ]
    const skuK = sku({ sku_id: 'K', weight_kg: 1600 })
    const skuJ = sku({ sku_id: 'J', height_mm: 1500 })
    render(<UnplaceableBanner unplaceable={entries} skus={[skuK, skuJ]} pallet={pallet} constraints={constraints} unitSystem="metric" />)
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
  })
})
