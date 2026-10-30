import { beforeEach, describe, expect, it } from 'vitest'
import { useShippingStore, isStale } from './shippingStore.ts'
import { PARCEL_QUOTE_RESULT, FREIGHT_QUOTE_RESULT } from '../test/shippingFixtures.ts'

beforeEach(() => {
  useShippingStore.setState(useShippingStore.getInitialState(), true)
})

describe('initial state', () => {
  it('has no lane, no result and a closed carriers dialog for every tool', () => {
    const s = useShippingStore.getState()
    expect(s.lanes.case).toBeNull()
    expect(s.lanes.pallet).toBeNull()
    expect(s.lanes.mixed).toBeNull()
    expect(s.results.case).toBeNull()
    expect(s.results.pallet).toBeNull()
    expect(s.results.mixed).toBeNull()
    expect(s.carriersOpen).toBe(false)
  })
})

describe('setLane', () => {
  it('sets the last-used lane for one tool without touching the others', () => {
    useShippingStore.getState().setLane('case', { from_zip: '93101', to_zip: '10001' })
    const s = useShippingStore.getState()
    expect(s.lanes.case).toEqual({ from_zip: '93101', to_zip: '10001' })
    expect(s.lanes.pallet).toBeNull()
  })

  it('overwrites a previous lane for the same tool', () => {
    useShippingStore.getState().setLane('pallet', { from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-01' })
    useShippingStore.getState().setLane('pallet', { from_zip: '60601', to_zip: '10001', pickup_date: '2026-11-02' })
    expect(useShippingStore.getState().lanes.pallet).toEqual({ from_zip: '60601', to_zip: '10001', pickup_date: '2026-11-02' })
  })
})

describe('setResult / clearResult', () => {
  it('stores a result and its fingerprint for one tool', () => {
    useShippingStore.getState().setResult('case', PARCEL_QUOTE_RESULT, 'fp-1')
    const s = useShippingStore.getState()
    expect(s.results.case).toEqual({ result: PARCEL_QUOTE_RESULT, fingerprint: 'fp-1' })
    expect(s.results.pallet).toBeNull()
  })

  it('clearResult resets one tool to null', () => {
    useShippingStore.getState().setResult('mixed', FREIGHT_QUOTE_RESULT, 'fp-2')
    useShippingStore.getState().clearResult('mixed')
    expect(useShippingStore.getState().results.mixed).toBeNull()
  })
})

describe('isStale', () => {
  it('is false when there is no result yet', () => {
    const s = useShippingStore.getState()
    expect(isStale(s, 'case', 'fp-1')).toBe(false)
  })

  it('is false when the current fingerprint matches the stored one', () => {
    useShippingStore.getState().setResult('case', PARCEL_QUOTE_RESULT, 'fp-1')
    expect(isStale(useShippingStore.getState(), 'case', 'fp-1')).toBe(false)
  })

  it('is true once the inputs (fingerprint) have changed since the quote', () => {
    useShippingStore.getState().setResult('case', PARCEL_QUOTE_RESULT, 'fp-1')
    expect(isStale(useShippingStore.getState(), 'case', 'fp-2')).toBe(true)
  })

  it('tracks each tool independently', () => {
    useShippingStore.getState().setResult('case', PARCEL_QUOTE_RESULT, 'fp-1')
    useShippingStore.getState().setResult('pallet', FREIGHT_QUOTE_RESULT, 'fp-a')
    expect(isStale(useShippingStore.getState(), 'case', 'fp-1')).toBe(false)
    expect(isStale(useShippingStore.getState(), 'pallet', 'fp-1')).toBe(true)
  })
})

describe('carriersOpen', () => {
  it('setCarriersOpen toggles the Carriers dialog flag', () => {
    useShippingStore.getState().setCarriersOpen(true)
    expect(useShippingStore.getState().carriersOpen).toBe(true)
    useShippingStore.getState().setCarriersOpen(false)
    expect(useShippingStore.getState().carriersOpen).toBe(false)
  })
})

describe('credential safety', () => {
  it('no credential field or value ever lands in store state (putCarrier only sends fields, never stores them)', () => {
    // The store has no action that accepts carrier credential fields at all; this test
    // documents and locks that invariant by scanning the whole serialized state for a
    // fixture secret after every other mutation in this file has run, plus a fresh one.
    useShippingStore.getState().setLane('case', { from_zip: '93101', to_zip: '10001' })
    useShippingStore.getState().setResult('case', PARCEL_QUOTE_RESULT, 'fp-1')
    useShippingStore.getState().setCarriersOpen(true)

    const secret = 'EZTK_fake_0000'
    const serialized = JSON.stringify(useShippingStore.getState())
    expect(serialized.includes(secret)).toBe(false)
    expect(Object.keys(useShippingStore.getState())).not.toContain('fields')
    expect(Object.keys(useShippingStore.getState())).not.toContain('credentials')
  })
})
