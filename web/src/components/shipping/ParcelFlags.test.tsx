import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ParcelFlags, collectFlagBadges, collectFlagSentences } from './ParcelFlags.tsx'
import { E1_ESTIMATE, E5_ESTIMATE, E6_ESTIMATE } from '../../test/shippingFixtures.ts'

const E1 = E1_ESTIMATE.packages[0]!.by_carrier
const E5 = E5_ESTIMATE.packages[0]!.by_carrier
const E6 = E6_ESTIMATE.packages[0]!.by_carrier

describe('collectFlagBadges', () => {
  it('returns no badges for a candidate with no flags on any carrier (E1)', () => {
    expect(collectFlagBadges(E1)).toEqual([])
  })

  it('groups the same code across carriers into one badge, carrying both carriers’ text (E5 AH)', () => {
    const badges = collectFlagBadges(E5)
    const ah = badges.find((b) => b.code === 'AH')
    expect(ah).toBeDefined()
    expect(ah!.label).toBe('AH')
    expect(ah!.title).toContain('FedEx: length + girth 118 in exceeds 105 in')
    expect(ah!.title).toContain('UPS: cube 12,600 in3 exceeds 10,368 in3')
  })

  it('renames usps_dim_capped to "USPS DIM cap" (E5)', () => {
    const badges = collectFlagBadges(E5)
    const dimCap = badges.find((b) => b.code === 'usps_dim_capped')
    expect(dimCap).toBeDefined()
    expect(dimCap!.label).toBe('USPS DIM cap')
    expect(dimCap!.srText).toContain('USPS DIM cap flag')
  })

  it('keeps USPS nonstd and USPS oversize/over max as distinct badges by code (E6)', () => {
    const badges = collectFlagBadges(E6)
    const labels = badges.map((b) => b.label)
    expect(labels).toContain('Large')
    expect(labels).toContain('USPS over max')
    expect(labels).toContain('USPS nonstd')
  })
})

describe('collectFlagSentences', () => {
  it('lists one sentence per flag instance, not deduped across carriers (E5)', () => {
    const sentences = collectFlagSentences(E5)
    expect(sentences).toContain('FedEx AH: length + girth 118 in exceeds 105 in.')
    expect(sentences).toContain('UPS AH: cube 12,600 in3 exceeds 10,368 in3.')
    expect(sentences).toContain('USPS USPS DIM cap: DIM weight 91 lb is billed at the 70 lb USPS cap.')
    // Both USPS nonstd sub-flags appear as separate sentences.
    expect(sentences.filter((s) => s.startsWith('USPS USPS nonstd:')).length).toBe(2)
  })
})

describe('ParcelFlags component', () => {
  it('renders "—" when there are no flags (E1)', () => {
    render(<ParcelFlags estimate={E1} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })

  it('renders a badge with a tooltip (title) and sr-only text for each distinct flag (E6)', () => {
    render(<ParcelFlags estimate={E6} />)
    const largeBadge = screen.getByText('Large', { selector: 'span.badge' })
    expect(largeBadge).toHaveAttribute('title')
    expect(largeBadge.title).toContain('longest side 100 in exceeds 96 in')
    expect(screen.getByText(/Large flag:/)).toBeInTheDocument()
  })
})
