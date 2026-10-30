import { describe, expect, it } from 'vitest'
import {
  EMPTY_ORDER_MESSAGE,
  MAX_CASES_PER_LAYER,
  OVER_LIMIT_TEXT,
  SINGLE_LAYER_TEXT,
  SEPARATE_STRATEGY_SENTENCE,
  STALE_RESULTS_MESSAGE,
  buildCopiesNote,
  casesNotPlacedSuffix,
  footprintTooFineSentence,
  footprintTooLargeSentence,
  layerLine,
  loadCentreLine,
  orderTotalsLine,
  summaryLine,
  tooHeavySentence,
  tooTallSentence,
  topOnlyPalletsNote,
  unplaceableFallbackSentence,
} from './mixedText.ts'

describe('EMPTY_ORDER_MESSAGE / SEPARATE_STRATEGY_SENTENCE', () => {
  it('are the §8/§8.1 sentences verbatim', () => {
    expect(EMPTY_ORDER_MESSAGE).toBe('Add SKUs or paste rows from a spreadsheet to build pallets')
    expect(SEPARATE_STRATEGY_SENTENCE).toBe("Each SKU on its own pallets — mixing didn't save a pallet.")
  })
})

describe('STALE_RESULTS_MESSAGE (R27.2)', () => {
  it('is the controller-specified sentence verbatim', () => {
    expect(STALE_RESULTS_MESSAGE).toBe('These results are for the previous order. Press Build pallets to update.')
  })
})

describe('summaryLine', () => {
  const summary = { pallets: 7, builds: 3, cases: 1240, lower_bound: { value: 5 }, volume_used_frac: 0.71, mixed_layers: 2 }

  it('matches the §8 example verbatim, metric', () => {
    expect(summaryLine(summary, 'metric')).toBe('7 pallets (3 builds) · 1,240 cases · at least 5 pallets · 71% of usable volume · 2 mixed layers')
  })

  it('is the same in imperial (the summary line has no length/weight units)', () => {
    expect(summaryLine(summary, 'imperial')).toBe('7 pallets (3 builds) · 1,240 cases · at least 5 pallets · 71% of usable volume · 2 mixed layers')
  })

  it('omits the mixed-layers clause when there are none', () => {
    expect(summaryLine({ ...summary, mixed_layers: 0 }, 'metric')).toBe('7 pallets (3 builds) · 1,240 cases · at least 5 pallets · 71% of usable volume')
  })

  it('singularizes pallet/build/case/mixed-layer at 1', () => {
    const one = { pallets: 1, builds: 1, cases: 1, lower_bound: { value: 1 }, volume_used_frac: 0.5, mixed_layers: 1 }
    expect(summaryLine(one, 'metric')).toBe('1 pallet (1 build) · 1 case · at least 1 pallet · 50% of usable volume · 1 mixed layer')
  })
})

describe('orderTotalsLine (R27.4: singular SKU + thousands separators)', () => {
  it('matches the §8 example verbatim, metric, plural', () => {
    expect(orderTotalsLine(3, 10, 74, 'metric')).toBe('3 SKUs · 10 cases · 74.0 kg total weight')
  })

  it('singularizes "SKU" at exactly 1', () => {
    expect(orderTotalsLine(1, 4, 40, 'imperial')).toBe('1 SKU · 4 cases · 88.2 lb total weight')
  })

  it('adds thousands separators to cases and weight, matching the R23 large-order banner', () => {
    expect(orderTotalsLine(1, 4001, 20005, 'metric')).toBe('1 SKU · 4,001 cases · 20,005.0 kg total weight')
  })

  it('adds a thousands separator to the SKU count too', () => {
    expect(orderTotalsLine(1000, 1000, 1000, 'metric')).toBe('1,000 SKUs · 1,000 cases · 1,000.0 kg total weight')
  })

  it('renders zeroes for an empty order', () => {
    expect(orderTotalsLine(0, 0, 0, 'metric')).toBe('0 SKUs · 0 cases · 0.0 kg total weight')
  })
})

describe('buildCopiesNote', () => {
  it('matches the §8 example verbatim', () => {
    expect(buildCopiesNote('B1', 12)).toBe('Build B1 × 12 pallets')
  })

  it('singularizes at 1 copy', () => {
    expect(buildCopiesNote('B2', 1)).toBe('Build B2 × 1 pallet')
  })
})

describe('layerLine', () => {
  it('matches the §8 full-layer example verbatim, metric', () => {
    const line = layerLine(0, 'full', [{ sku_id: 'A', count: 10 }], 'metric', { length_mm: 400, width_mm: 300, height_mm: 250 })
    expect(line).toBe('Layer 1 · Full · 10 × A (400 × 300 × 250 mm)')
  })

  it('matches the §8 mixed-layer example verbatim (no dims)', () => {
    const line = layerLine(5, 'mixed', [{ sku_id: 'B', count: 3 }, { sku_id: 'C', count: 1 }], 'metric')
    expect(line).toBe('Layer 6 · Mixed · 3 × B, 1 × C')
  })

  it('matches the §8 top-only example verbatim', () => {
    const line = layerLine(6, 'top', [{ sku_id: 'T', count: 2 }], 'metric')
    expect(line).toBe('Layer 7 · Top only · 2 × T')
  })

  it('labels a partial layer "Partial" and still shows dims', () => {
    const line = layerLine(1, 'partial', [{ sku_id: 'A', count: 5 }], 'metric', { length_mm: 400, width_mm: 300, height_mm: 250 })
    expect(line).toBe('Layer 2 · Partial · 5 × A (400 × 300 × 250 mm)')
  })

  it('converts dims to inches in imperial, rounded', () => {
    // 400 mm / 25.4 = 15.748..., rounds to 16; 300 mm -> 11.81 -> 12; 250 mm -> 9.84 -> 10.
    const line = layerLine(0, 'full', [{ sku_id: 'A', count: 10 }], 'imperial', { length_mm: 400, width_mm: 300, height_mm: 250 })
    expect(line).toBe('Layer 1 · Full · 10 × A (16 × 12 × 10 in)')
  })
})

describe('unplaceable sentences (§8.1)', () => {
  it('tooTallSentence matches the §8.1 example verbatim, metric', () => {
    expect(tooTallSentence('K', 1500, 1374, 'metric')).toBe('SKU K is 1,500 mm tall in its allowed orientations; the pallet allows 1,374 mm of load.')
  })

  it('tooTallSentence converts to inches, rounded, in imperial', () => {
    // 1500/25.4 = 59.05... -> 59; 1374/25.4 = 54.09... -> 54
    expect(tooTallSentence('K', 1500, 1374, 'imperial')).toBe('SKU K is 59 in tall in its allowed orientations; the pallet allows 54 in of load.')
  })

  it('footprintTooLargeSentence matches the §8.1 example verbatim, metric', () => {
    expect(footprintTooLargeSentence('K', 1300, 1100, 1219.2, 1016, 'metric')).toBe(
      "SKU K is 1,300 × 1,100 mm; the pallet deck is 1,219 × 1,016 mm and mixed pallets don't overhang.",
    )
  })

  it('footprintTooLargeSentence converts to inches, rounded, in imperial (W5-I1)', () => {
    // 1300/25.4 = 51.18... -> 51; 1100/25.4 = 43.3... -> 43; 1219.2/25.4 = 48; 1016/25.4 = 40.
    expect(footprintTooLargeSentence('K', 1300, 1100, 1219.2, 1016, 'imperial')).toBe(
      "SKU K is 51 × 43 in; the pallet deck is 48 × 40 in and mixed pallets don't overhang.",
    )
  })

  it('tooHeavySentence matches the §8.1 example verbatim, metric', () => {
    expect(tooHeavySentence('K', 1600, 1475, 'metric')).toBe('One case of SKU K weighs 1,600 kg; the pallet allows 1,475 kg of load.')
  })

  it('tooHeavySentence converts to pounds, rounded, in imperial', () => {
    // 1600/0.45359237 = 3527.4 -> 3527; 1475/0.45359237 = 3252.86 -> 3252
    expect(tooHeavySentence('K', 1600, 1475, 'imperial')).toBe('One case of SKU K weighs 3,527 lb; the pallet allows 3,252 lb of load.')
  })

  it('footprintTooFineSentence always says "more than 1,200" (R11: the named cap, never an estimate)', () => {
    expect(MAX_CASES_PER_LAYER).toBe(1200)
    expect(footprintTooFineSentence('K')).toBe(
      "SKU K is very small for this pallet (more than 1,200 would fit in one layer). Pack it into a larger case first — the Case design tool can size one.",
    )
  })

  it('footprintTooFineSentence ignores any per-layer-count arg — it only takes the SKU id (R11)', () => {
    // No second parameter exists any more; calling with just the id is the whole contract.
    expect(footprintTooFineSentence('J')).toBe(
      "SKU J is very small for this pallet (more than 1,200 would fit in one layer). Pack it into a larger case first — the Case design tool can size one.",
    )
  })

  it('casesNotPlacedSuffix pluralizes', () => {
    expect(casesNotPlacedSuffix(60)).toBe('60 cases not placed.')
    expect(casesNotPlacedSuffix(1)).toBe('1 case not placed.')
  })
})

describe('unplaceableFallbackSentence (R11: stale SKU no longer in the grid)', () => {
  it('builds "SKU K can\'t be placed on this pallet (REASON)." from the result\'s own sku_id and reason', () => {
    expect(unplaceableFallbackSentence('K', 'FOOTPRINT_TOO_FINE')).toBe("SKU K can't be placed on this pallet (FOOTPRINT_TOO_FINE).")
  })

  it('uses whatever reason code is passed, verbatim', () => {
    expect(unplaceableFallbackSentence('J', 'TOO_TALL')).toBe("SKU J can't be placed on this pallet (TOO_TALL).")
  })
})

describe('topOnlyPalletsNote (§8.1)', () => {
  it('matches the sentence shape verbatim, plural', () => {
    expect(topOnlyPalletsNote(3, ['T1', 'T2'])).toBe('3 pallets carry only top-only items (SKUs T1, T2). Unmark Top only to let them go lower.')
  })

  it('singularizes pallet/carries at 1', () => {
    expect(topOnlyPalletsNote(1, ['T1'])).toBe('1 pallet carries only top-only items (SKUs T1). Unmark Top only to let them go lower.')
  })
})

// --- loadCentreLine / OVER_LIMIT_TEXT (task W13, B8: build-list header, build-table column) ---

describe('OVER_LIMIT_TEXT', () => {
  it('is the verbatim wording B8 names for a build over its off-centre limit', () => {
    expect(OVER_LIMIT_TEXT).toBe('over limit')
  })
})

describe('loadCentreLine', () => {
  it('matches the B8 example verbatim, metric (rounded whole mm, comma convention)', () => {
    expect(loadCentreLine(167.9, 'metric')).toBe('Load centre: 168 mm off centre')
  })

  it('converts to inches, rounded, in imperial', () => {
    // 167.9 / 25.4 = 6.610... -> 7
    expect(loadCentreLine(167.9, 'imperial')).toBe('Load centre: 7 in off centre')
  })

  it('shows 0 for a perfectly centred load', () => {
    expect(loadCentreLine(0, 'metric')).toBe('Load centre: 0 mm off centre')
  })

  it('adds a thousands separator for a large offset', () => {
    expect(loadCentreLine(1234, 'metric')).toBe('Load centre: 1,234 mm off centre')
  })
})

describe('SINGLE_LAYER_TEXT (B5, W13-C1)', () => {
  it('matches the PDF wording exactly', () => {
    expect(SINGLE_LAYER_TEXT).toBe("Single layer — can't be rebalanced by stacking")
  })
})
