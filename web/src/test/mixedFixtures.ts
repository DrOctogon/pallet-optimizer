import type { MixedPalletInputs, MixedPalletResult } from '../lib/mixedSchema.ts'

/**
 * Hand-written v4 fixture for criterion 11's three SKUs (spec §1 acceptance criteria 3 and 11):
 * X 400×300×250 mm, 10 kg, qty 4 and Y 400×300×250 mm, 8 kg, qty 4 (both upright H, criterion 3)
 * plus top-only SKU T 300×200×150 mm, 1 kg, qty 2 (criterion 11) → 1 pallet, build B1 × 1,
 * layer 0 mixed (8 cases: X×4 + Y×4), layer 1 top (2 cases: T×2).
 *
 * Pallet and limits are the acceptance-criteria preamble's (§1): GMA 1219.2 × 1016 × 150 mm,
 * 25 kg; `max_load_height_mm` 1524 (1374 mm of load), `max_gross_weight_kg` 1500,
 * `min_support_frac` 0.75.
 *
 * Geometry is hand-placed, plausible and internally consistent (no overlaps, inside the deck,
 * totals add up) — it is not a solver-generated golden file. Task A1 replaces this fixture's
 * role with `docs/contract/mixed-pallet-{request,result}.v4.example.json`, generated from the
 * real solver on this same scenario, in the commit that adds a web zod-parse test of it (plan
 * "Wire format" note).
 */
export const MIXED_FIXTURE_REQUEST: MixedPalletInputs = {
  schema_version: 4,
  mode: 'mixed_pallet',
  skus: [
    {
      sku_id: 'X',
      name: null,
      length_mm: 400,
      width_mm: 300,
      height_mm: 250,
      weight_kg: 10,
      qty: 4,
      allowed_upright: ['H'],
      max_load_on_top_kg: null,
      top_only: false,
    },
    {
      sku_id: 'Y',
      name: null,
      length_mm: 400,
      width_mm: 300,
      height_mm: 250,
      weight_kg: 8,
      qty: 4,
      allowed_upright: ['H'],
      max_load_on_top_kg: null,
      top_only: false,
    },
    {
      sku_id: 'T',
      name: null,
      length_mm: 300,
      width_mm: 200,
      height_mm: 150,
      weight_kg: 1,
      qty: 2,
      allowed_upright: ['H'],
      max_load_on_top_kg: null,
      top_only: true,
    },
  ],
  pallet: { name: 'GMA 48x40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 150, weight_kg: 25 },
  constraints: { max_load_height_mm: 1524, max_gross_weight_kg: 1500, min_support_frac: 0.75, max_cog_offset_mm: null },
}

// Layer 0 (mixed): a 3-column × 3-row grid of 400×300 mm footprints (3×400=1200 ≤ 1219.2 mm deck
// length; 3×300=900 ≤ 1016 mm deck width) fills 8 of its 9 cells — X in the first 4 emission-order
// cells, Y in the next 4, the 9th cell left empty. All upright H, dz 250 mm, z 0 (on the deck).
const LAYER0_X_Y_POSITIONS: Array<{ x: number; y: number }> = [
  { x: 0, y: 0 },
  { x: 400, y: 0 },
  { x: 800, y: 0 },
  { x: 0, y: 300 },
  { x: 400, y: 300 },
  { x: 800, y: 300 },
  { x: 0, y: 600 },
  { x: 400, y: 600 },
]

export const MIXED_FIXTURE_RESULT: MixedPalletResult = {
  schema_version: 4,
  mode: 'mixed_pallet',
  summary: {
    pallets: 1,
    builds: 1,
    cases: 10,
    lower_bound: { volume: 1, weight: 1, value: 1 },
    volume_used_frac: 0.1517,
    full_layers: 0,
    mixed_layers: 1,
    strategy: 'mixed',
    plan: 'mixed/extreme_point/0.15',
    top_only_pallets: 0,
    // B6 (task W13): the maximum cog_offset_mm over the one build below; no limit is set in
    // this fixture's constraints, so cog_within_limit is null, not an "over limit" state.
    max_cog_offset_mm: 143.5,
  },
  builds: [
    {
      build_id: 'B1',
      copies: 1,
      load_height_mm: 550, // R23/W7-M1: R13-consistent (150mm deck + 250mm + 150mm layers)
      gross_weight_kg: 99,
      // B1 (task W13): weight-weighted mean of the case centres below vs. the 1219.2×1016mm
      // deck centre (609.6, 508) — hand-computed from this fixture's own placements (see
      // task-W13-report.md for the arithmetic), not a solver-generated value.
      cog_offset_mm: 143.5,
      cog_within_limit: null,
      sku_counts: [
        { sku_id: 'X', cases: 4 },
        { sku_id: 'Y', cases: 4 },
        { sku_id: 'T', cases: 2 },
      ],
      layers: [
        {
          index: 0,
          kind: 'mixed',
          z_mm: 0,
          height_mm: 250,
          weight_kg: 72,
          placements: [
            ...LAYER0_X_Y_POSITIONS.slice(0, 4).map((p, i) => ({
              sku_id: 'X',
              x_mm: p.x,
              y_mm: p.y,
              z_mm: 0,
              dx_mm: 400,
              dy_mm: 300,
              dz_mm: 250,
              upright: 'H' as const,
              build_order: i + 1,
            })),
            ...LAYER0_X_Y_POSITIONS.slice(4, 8).map((p, i) => ({
              sku_id: 'Y',
              x_mm: p.x,
              y_mm: p.y,
              z_mm: 0,
              dx_mm: 400,
              dy_mm: 300,
              dz_mm: 250,
              upright: 'H' as const,
              build_order: i + 5,
            })),
          ],
        },
        {
          index: 1,
          kind: 'top',
          z_mm: 250,
          height_mm: 150,
          weight_kg: 2,
          placements: [
            { sku_id: 'T', x_mm: 0, y_mm: 0, z_mm: 250, dx_mm: 300, dy_mm: 200, dz_mm: 150, upright: 'H', build_order: 9 },
            { sku_id: 'T', x_mm: 300, y_mm: 0, z_mm: 250, dx_mm: 300, dy_mm: 200, dz_mm: 150, upright: 'H', build_order: 10 },
          ],
        },
      ],
    },
  ],
  sku_totals: [
    { sku_id: 'X', requested: 4, placed: 4, unplaceable: 0 },
    { sku_id: 'Y', requested: 4, placed: 4, unplaceable: 0 },
    { sku_id: 'T', requested: 2, placed: 2, unplaceable: 0 },
  ],
  unplaceable: [],
  meta: {
    timings_ms: { total: 12.3 },
    pool_degraded: false,
    plans_tried: [
      { plan: 'separate', pallets: 2, abandoned: false },
      { plan: 'mixed/extreme_point/0.15', pallets: 1, abandoned: false },
      { plan: 'mixed/max_rects/0.15', pallets: 1, abandoned: false },
      { plan: 'mixed/extreme_point/0', pallets: 1, abandoned: false },
      { plan: 'mixed/max_rects/0', pallets: 1, abandoned: false },
    ],
  },
}
