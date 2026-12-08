import { describe, expect, it } from 'vitest'
import {
  estimateRequestSchema,
  estimateResultSchema,
  packageEstimateSchema,
  carrierParcelEstimateSchema,
  flagSchema,
  handlingUnitEstimateSchema,
  shipmentEstimateSchema,
  laneSchema,
  freightLaneSchema,
  accessorialEnum,
  quoteParcelRequestSchema,
  quoteFreightRequestSchema,
  rateLineSchema,
  providerErrorOutSchema,
  quoteParcelResultSchema,
  quoteFreightResultSchema,
  compareEntrySchema,
  parcelModeResultSchema,
  carrierStatusSchema,
  carrierPutSchema,
  carrierTestResultSchema,
  savedLaneSchema,
  savedLaneInSchema,
  historyPageSchema,
  historySummarySchema,
  historyEntrySchema,
  errorCodeEnum,
} from './shippingSchema.ts'
import {
  E1_ESTIMATE,
  E5_ESTIMATE,
  E6_ESTIMATE,
  F1_HANDLING_UNIT,
  PARCEL_QUOTE_RESULT,
  FREIGHT_QUOTE_RESULT,
  CARRIERS_LIST,
} from '../test/shippingFixtures.ts'

describe('flagSchema', () => {
  it('parses a flag with a sub-code', () => {
    expect(flagSchema.safeParse({ code: 'USPS nonstd', sub: 'length_22_30', text: 'rule text' }).success).toBe(true)
  })

  it('parses a flag with sub: null', () => {
    expect(flagSchema.safeParse({ code: 'AH', sub: null, text: 'rule text' }).success).toBe(true)
  })

  it('rejects extra fields', () => {
    expect(flagSchema.safeParse({ code: 'AH', sub: null, text: 'x', extra: 1 }).success).toBe(false)
  })
})

describe('carrierParcelEstimateSchema', () => {
  it('rejects a float for cube_in3 (money/weight-adjacent integer field)', () => {
    const base = { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] }
    expect(carrierParcelEstimateSchema.safeParse(base).success).toBe(true)
    expect(carrierParcelEstimateSchema.safeParse({ ...base, cube_in3: 1920.5 }).success).toBe(false)
  })

  it('allows dim_lb: null', () => {
    const base = { dims_in: [12, 8, 6], cube_in3: 576, actual_lb: 4.409, actual_lb_up: 5, dim_lb: null, billable_lb: 5, flags: [], notes: [] }
    expect(carrierParcelEstimateSchema.safeParse(base).success).toBe(true)
  })
})

describe('estimateRequestSchema / estimateResultSchema round-trip against fixtures', () => {
  it('parses the E1, E5 and E6 estimate results', () => {
    expect(estimateResultSchema.safeParse(E1_ESTIMATE).success).toBe(true)
    expect(estimateResultSchema.safeParse(E5_ESTIMATE).success).toBe(true)
    expect(estimateResultSchema.safeParse(E6_ESTIMATE).success).toBe(true)
  })

  it('a package estimate round-trips through packageEstimateSchema', () => {
    const pkg = E5_ESTIMATE.packages[0]
    expect(packageEstimateSchema.safeParse(pkg).success).toBe(true)
  })

  it('an estimate request accepts packages and handling_units, rejects both empty', () => {
    const req = { schema_version: 1 as const, packages: [{ ref: 'c1', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12 }], handling_units: [] }
    expect(estimateRequestSchema.safeParse(req).success).toBe(true)
    expect(estimateRequestSchema.safeParse({ schema_version: 1, packages: [], handling_units: [] }).success).toBe(false)
  })

  it('rejects dimensions outside 1..20000mm', () => {
    const req = { schema_version: 1 as const, packages: [{ ref: 'c1', length_mm: 20001, width_mm: 300, height_mm: 250, weight_kg: 12 }], handling_units: [] }
    expect(estimateRequestSchema.safeParse(req).success).toBe(false)
  })
})

describe('handlingUnitEstimateSchema', () => {
  it('parses the F1 handling unit fixture', () => {
    expect(handlingUnitEstimateSchema.safeParse(F1_HANDLING_UNIT).success).toBe(true)
    expect(F1_HANDLING_UNIT.nmfc_class).toBe('100')
    expect(typeof F1_HANDLING_UNIT.nmfc_class).toBe('string')
  })

  it('rejects a numeric nmfc_class (must stay a string so "92.5" never floats)', () => {
    expect(handlingUnitEstimateSchema.safeParse({ ...F1_HANDLING_UNIT, nmfc_class: 100 }).success).toBe(false)
  })
})

describe('shipmentEstimateSchema', () => {
  it('rejects an unknown trucks_basis', () => {
    const base = { pallets: 12, weight_lb: 6000, linear_ft: 20.0, volume_ltl_advisory: false, trucks_53ft: 1, trucks_basis: 'exact', ftl_suggested: false }
    expect(shipmentEstimateSchema.safeParse(base).success).toBe(true)
    expect(shipmentEstimateSchema.safeParse({ ...base, trucks_basis: 'bogus' }).success).toBe(false)
  })
})

describe('laneSchema / freightLaneSchema', () => {
  it('accepts a valid ZIP and rejects a malformed one', () => {
    expect(laneSchema.safeParse({ from_zip: '93101', to_zip: '10001' }).success).toBe(true)
    expect(laneSchema.safeParse({ from_zip: '9310', to_zip: '10001' }).success).toBe(false)
    expect(laneSchema.safeParse({ from_zip: '93101-1234', to_zip: '10001' }).success).toBe(true)
  })

  it('freightLaneSchema requires pickup_date and rejects duplicate accessorials', () => {
    expect(freightLaneSchema.safeParse({ from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-01', accessorials: [] }).success).toBe(true)
    expect(
      freightLaneSchema.safeParse({
        from_zip: '93101',
        to_zip: '10001',
        pickup_date: '2026-11-01',
        accessorials: ['liftgate_pickup', 'liftgate_pickup'],
      }).success,
    ).toBe(false)
  })

  it('accessorialEnum matches the §4.3 vocabulary', () => {
    expect(accessorialEnum.options).toEqual([
      'liftgate_pickup',
      'liftgate_delivery',
      'residential_delivery',
      'limited_access_pickup',
      'limited_access_delivery',
      'inside_delivery',
      'appointment',
    ])
  })
})

describe('quoteParcelRequestSchema', () => {
  const base = {
    schema_version: 1 as const,
    tool: 'case' as const,
    lane: { from_zip: '93101', to_zip: '10001' },
    packages: [{ ref: 'c1', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 24 }],
    hazmat: false,
  }

  it('parses a valid request', () => {
    expect(quoteParcelRequestSchema.safeParse(base).success).toBe(true)
  })

  it('rejects more than 5 packages', () => {
    const packages = Array.from({ length: 6 }, (_, i) => ({ ...base.packages[0], ref: `c${i}` }))
    expect(quoteParcelRequestSchema.safeParse({ ...base, packages }).success).toBe(false)
  })

  it('rejects zero packages', () => {
    expect(quoteParcelRequestSchema.safeParse({ ...base, packages: [] }).success).toBe(false)
  })
})

describe('quoteFreightRequestSchema', () => {
  const base = {
    schema_version: 1 as const,
    tool: 'pallet' as const,
    hazmat: false,
    lane: { from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-01', accessorials: [] },
    handling_units: [{ ref: 'hu1', length_mm: 1219.2, width_mm: 1016, height_mm: 550, weight_kg: 99, count: 1, stackable: false }],
    modes: ['ltl'] as const,
  }

  it('parses a valid request', () => {
    expect(quoteFreightRequestSchema.safeParse(base).success).toBe(true)
  })

  it('rejects more than 20 handling-unit lines', () => {
    const handling_units = Array.from({ length: 21 }, (_, i) => ({ ...base.handling_units[0], ref: `hu${i}` }))
    expect(quoteFreightRequestSchema.safeParse({ ...base, handling_units }).success).toBe(false)
  })

  it('rejects duplicate modes', () => {
    expect(quoteFreightRequestSchema.safeParse({ ...base, modes: ['ltl', 'ltl'] }).success).toBe(false)
  })
})

describe('rateLineSchema', () => {
  it('rejects a non-integer amount_cents (money must be integer cents)', () => {
    const base = {
      provider: 'easypost',
      carrier: 'USPS',
      service_code: 'GroundAdvantage',
      service_name: 'USPS Ground Advantage',
      amount_cents: 820,
      currency: 'USD',
      rate_kind: 'account',
      environment: 'test',
    }
    expect(rateLineSchema.safeParse(base).success).toBe(true)
    expect(rateLineSchema.safeParse({ ...base, amount_cents: 820.5 }).success).toBe(false)
  })

  it('defaults basis to "quoted" and notes to []', () => {
    const base = {
      provider: 'easypost',
      carrier: 'USPS',
      service_code: 'GroundAdvantage',
      service_name: 'USPS Ground Advantage',
      amount_cents: 820,
      currency: 'USD',
      rate_kind: 'account',
      environment: 'test',
    }
    const parsed = rateLineSchema.parse(base)
    expect(parsed.basis).toBe('quoted')
    expect(parsed.notes).toEqual([])
  })
})

describe('providerErrorOutSchema / errorCodeEnum', () => {
  // R24 (W-I1): the Python wire model's `code` is an open `str` (no Literal) — only
  // `quotes/errors.py`'s constructor enforces the known vocabulary before serializing out.
  // A closed zod enum here would throw on the *entire* response (lines included) the day the
  // API adds a 14th code before the web redeploys, defeating the whole point of `errors: []`
  // existing for partial degradation (spec §1.4). So `code` must accept any non-empty string.
  it('accepts an unrecognized/future error code (open string, not a closed enum)', () => {
    expect(providerErrorOutSchema.safeParse({ provider: 'fedex', code: 'some_future_code', message: 'x' }).success).toBe(true)
  })

  it('still requires code to be a string', () => {
    expect(providerErrorOutSchema.safeParse({ provider: 'fedex', code: 123, message: 'x' }).success).toBe(false)
    expect(providerErrorOutSchema.safeParse({ provider: 'fedex', code: null, message: 'x' }).success).toBe(false)
  })

  it('accepts every known §4.4 error code', () => {
    for (const code of errorCodeEnum.options) {
      expect(providerErrorOutSchema.safeParse({ provider: null, code, message: 'x' }).success).toBe(true)
    }
  })

  it('exports the known-code vocabulary separately for UI copy, unused for wire validation', () => {
    expect(errorCodeEnum.options).toContain('not_connected')
    expect(errorCodeEnum.options).toContain('carrier_error')
  })
})

describe('quoteParcelResultSchema / quoteFreightResultSchema against fixtures', () => {
  it('parses the parcel quote fixture (2 provider lines, 1 error)', () => {
    const r = quoteParcelResultSchema.safeParse(PARCEL_QUOTE_RESULT)
    expect(r.success).toBe(true)
    expect(PARCEL_QUOTE_RESULT.packages[0].lines).toHaveLength(2)
    expect(PARCEL_QUOTE_RESULT.packages[0].lines.some((l) => l.environment === 'test')).toBe(true)
    expect(PARCEL_QUOTE_RESULT.errors).toHaveLength(1)
  })

  it('parses the freight quote fixture (ltl, ftl, parcel, compare)', () => {
    const r = quoteFreightResultSchema.safeParse(FREIGHT_QUOTE_RESULT)
    expect(r.success).toBe(true)
    expect(FREIGHT_QUOTE_RESULT.ltl.length).toBeGreaterThan(0)
    expect(FREIGHT_QUOTE_RESULT.ftl.length).toBeGreaterThan(0)
    expect(FREIGHT_QUOTE_RESULT.parcel?.lines.every((l) => l.basis === 'scaled_estimate')).toBe(true)
    expect(FREIGHT_QUOTE_RESULT.compare.some((c) => c.mode === 'parcel' && c.basis === 'scaled_estimate')).toBe(true)
    expect(compareEntrySchema.safeParse(FREIGHT_QUOTE_RESULT.compare[0]).success).toBe(true)
    expect(parcelModeResultSchema.safeParse(FREIGHT_QUOTE_RESULT.parcel).success).toBe(true)
  })
})

describe('carrierStatusSchema / carrierPutSchema / carrierTestResultSchema', () => {
  it('parses the carriers list fixture including a gated fedex row', () => {
    expect(carrierStatusSchema.safeParse(CARRIERS_LIST[0]).success).toBe(true)
    const fedex = CARRIERS_LIST.find((c) => c.provider === 'fedex')
    expect(fedex?.gates).toEqual({ ltl: 'FedEx Freight: available after connection setup' })
  })

  it('carrierPutSchema accepts an empty fields object (keeps stored values)', () => {
    expect(carrierPutSchema.safeParse({ environment: 'test', fields: {} }).success).toBe(true)
  })

  it('carrierTestResultSchema parses ok/message', () => {
    expect(carrierTestResultSchema.safeParse({ ok: true, message: 'OK' }).success).toBe(true)
  })
})

describe('savedLaneSchema / savedLaneInSchema', () => {
  it('parses a saved lane', () => {
    const lane = { id: 'l1', name: 'West Coast', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [], created_at: '2026-01-01T00:00:00Z' }
    expect(savedLaneSchema.safeParse(lane).success).toBe(true)
    expect(savedLaneInSchema.safeParse({ name: 'West Coast', from_zip: '93101', to_zip: '10001' }).success).toBe(true)
  })
})

describe('historyPageSchema / historySummarySchema / historyEntrySchema', () => {
  it('parses a history page and an expanded entry', () => {
    const summary = {
      id: 'h1',
      created_at: '2026-01-01T00:00:00Z',
      tool: 'case' as const,
      kind: 'parcel' as const,
      from_zip: '93101',
      to_zip: '10001',
      cheapest_cents: 820,
      providers: ['easypost'],
    }
    expect(historySummarySchema.safeParse(summary).success).toBe(true)
    expect(historyPageSchema.safeParse({ items: [summary], total: 1 }).success).toBe(true)
    const { id, created_at, tool, kind } = summary
    expect(
      historyEntrySchema.safeParse({ id, created_at, tool, kind, request: { tool: 'case' }, response: { packages: [] } }).success,
    ).toBe(true)
  })

  // R24 (W-I2): the Python response model (`HistorySummary.from_zip`/`to_zip`) is a plain
  // `str` with no `Field(pattern=...)`, unlike Lane/FreightLane/SavedLaneIn which do
  // pattern-validate at write time. A row written by a path that bypasses that request-time
  // validator (migration, manual DB fix, future bulk import) must not take down the *entire*
  // listHistory() page just because one row's ZIP looks odd.
  it('does not enforce a ZIP pattern on from_zip/to_zip (matches the open Python response model)', () => {
    const summary = {
      id: 'h2',
      created_at: '2026-01-01T00:00:00Z',
      tool: 'pallet' as const,
      kind: 'freight' as const,
      from_zip: 'not-a-zip',
      to_zip: '',
      cheapest_cents: null,
      providers: [],
    }
    expect(historySummarySchema.safeParse(summary).success).toBe(true)
  })
})
