import { describe, expect, it } from 'vitest'
import {
  estimateRequestSchema,
  estimateResultSchema,
  quoteParcelRequestSchema,
  quoteParcelResultSchema,
  quoteFreightRequestSchema,
  quoteFreightResultSchema,
} from './shippingSchema.ts'
import shippingEstimateRequest from '../../../docs/contract/shipping-estimate-request.v1.example.json'
import shippingEstimateResult from '../../../docs/contract/shipping-estimate-result.v1.example.json'
import parcelQuoteRequest from '../../../docs/contract/parcel-quote-request.v1.example.json'
import parcelQuoteResult from '../../../docs/contract/parcel-quote-result.v1.example.json'
import freightQuoteRequest from '../../../docs/contract/freight-quote-request.v1.example.json'
import freightQuoteResult from '../../../docs/contract/freight-quote-result.v1.example.json'

// Task 14: the committed docs/contract/{shipping-estimate,parcel-quote,freight-quote}-*.v1
// example files -- the same files api/tests/test_contract_shipping.py asserts against and
// that scripts/gen_contract.py generates via the REAL quote engine + fake provider -- parse
// against this directory's own zod schemas (the single cross-lane source of truth for the
// Phase 6 wire shapes).

describe('shipping-estimate v1 contract', () => {
  it('parses the committed request as valid EstimateRequest', () => {
    expect(() => estimateRequestSchema.parse(shippingEstimateRequest)).not.toThrow()
  })

  it('parses the committed result as a valid EstimateResult', () => {
    const parsed = estimateResultSchema.parse(shippingEstimateResult)
    expect(parsed.packages).toHaveLength(1)
    // The F1 handling unit (spec §2.3 worked example): 8.9287 lb/ft3 -> class "100".
    expect(parsed.handling_units[0]?.nmfc_class).toBe('100')
    expect(parsed.shipment?.trucks_basis).toBe('exact')
  })
})

describe('parcel-quote v1 contract', () => {
  it('parses the committed request as valid QuoteParcelRequest', () => {
    expect(() => quoteParcelRequestSchema.parse(parcelQuoteRequest)).not.toThrow()
  })

  it('parses the committed result as a valid QuoteParcelResult, with real fake-provider lines', () => {
    const parsed = quoteParcelResultSchema.parse(parcelQuoteResult)
    expect(parsed.errors).toHaveLength(0)
    expect(parsed.packages).toHaveLength(2)
    for (const pkg of parsed.packages) {
      expect(pkg.lines.length).toBeGreaterThan(0)
      expect(pkg.lines.every((line) => line.provider === 'fake')).toBe(true)
      expect(pkg.cheapest).not.toBeNull()
    }
  })
})

describe('freight-quote v1 contract', () => {
  it('parses the committed request as valid QuoteFreightRequest', () => {
    expect(() => quoteFreightRequestSchema.parse(freightQuoteRequest)).not.toThrow()
  })

  it('parses the committed result as a valid QuoteFreightResult, with ltl/ftl/parcel lines and compare', () => {
    const parsed = quoteFreightResultSchema.parse(freightQuoteResult)
    expect(parsed.ltl.length).toBeGreaterThan(0)
    expect(parsed.ftl.length).toBeGreaterThan(0)
    expect(parsed.parcel?.lines.length).toBeGreaterThan(0)
    expect(parsed.parcel?.lines.every((line) => line.basis === 'scaled_estimate')).toBe(true)

    const modes = new Set(parsed.compare.map((entry) => entry.mode))
    expect(modes).toEqual(new Set(['ltl', 'ftl', 'parcel']))

    // FedEx (LTL) and Loadsmart (FTL) are gated (spec §3.1a): only `fake` is connected in
    // this example, so both still show their real gate error rather than being omitted.
    const gated = new Map(parsed.errors.map((err) => [`${err.provider}:${err.mode}`, err.code]))
    expect(gated.get('fedex:ltl')).toBe('provider_not_available')
    expect(gated.get('loadsmart:ftl')).toBe('provider_not_available')
  })
})
