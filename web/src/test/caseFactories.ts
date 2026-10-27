import type { Candidate, CaseDesignResult } from '../lib/caseSchema.ts'
import type { CandidateV3, CaseDesignResultV3 } from '../lib/caseSchemaV3.ts'
import { makeCaseDesignResult, makeCaseDesignResultV3 } from './factories.ts'

/** The excluded-entry shape, with `reason` widened to `string` (see note on `makeExcludedEntry`). */
export type ExcludedEntryLike = Omit<CaseDesignResult['excluded'][number], 'reason'> & { reason: string }

/**
 * A valid Candidate from the plan's Wire Format v2 result example (rank 1, 4 × 3 × 1,
 * 408 × 158 × 216 mm outside, 1,224 units/pallet); override any field for a specific test.
 */
export function makeCandidate(overrides?: Partial<Candidate>): Candidate {
  const base: Candidate = {
    candidate_key: 'rsc|c|4000|2,2,4|0|408000x158000x216000|12|H',
    rank: 1,
    source: 'search',
    library_case_id: null,
    arrangement: { nx: 4, ny: 3, nz: 1, product_axes: ['L', 'W', 'H'] },
    units_per_case: 12,
    inside_mm: { length: 400, width: 150, height: 200 },
    outside_mm: { length: 408, width: 158, height: 216 },
    blank_mm: { length: 1151, height: 355 },
    board_area_m2: 0.408605,
    board_weight_kg: 0.196784,
    gross_weight_kg: 6.196784,
    case_fill: 1.0,
    pallet_case: { id: null, length_mm: 408, width_mm: 158, height_mm: 216, weight_kg: 6.196784, allowed_upright: ['H'] },
    pallet: {
      solution_key: 'H|pinwheel|17|6',
      family: 'pinwheel',
      cases_per_layer: 17,
      layers: 6,
      cases_per_pallet: 102,
      upright: 'H',
      proven_optimal: true,
      cube_efficiency: 0.72,
      load_height_mm: 1296,
      gross_weight_kg: 654.07,
      limiting_factor: 'height',
    },
    units_per_pallet: 1224,
    upper_bound_units: 1224,
    board_area_per_unit_m2: 0.03405,
    board_weight_per_unit_g: 16.398681,
    best_tradeoff: true,
    warnings: [],
  }
  return { ...base, ...overrides }
}

/**
 * A valid excluded entry (rank-less, no pallet fit). `reason` accepts any string so tests can
 * exercise an excluded reason not yet in `caseSchema.ts`'s enum — e.g. `NO_PALLET_FIT` (§11a),
 * which `CaseNotices` must translate even before a parallel task adds it to the schema.
 */
export function makeExcludedEntry(overrides?: Partial<ExcludedEntryLike>): ExcludedEntryLike {
  const base: ExcludedEntryLike = {
    candidate_key: 'rsc|c|4000|2,2,4|0|500000x500000x500000|1|H',
    arrangement: { nx: 1, ny: 1, nz: 1, product_axes: ['L', 'W', 'H'] },
    outside_mm: { length: 500, width: 500, height: 500 },
    reason: 'PALLET_PROBLEM_TOO_LARGE',
  }
  return { ...base, ...overrides }
}

/** A CaseDesignResult-shaped value, with `excluded[].reason` widened to `string` (see `ExcludedEntryLike`). */
export type CaseResultLike = Omit<CaseDesignResult, 'excluded'> & { excluded: ExcludedEntryLike[] }

/** A CaseDesignResult carrying the given candidates (default: one makeCandidate()); `excluded`
 * in `overrides` may use `makeExcludedEntry`'s widened `reason`. */
export function makeCaseResult(candidates: Candidate[] = [makeCandidate()], overrides?: Partial<CaseResultLike>): CaseResultLike {
  return makeCaseDesignResult({ candidates, ...overrides } as Partial<CaseDesignResult>) as unknown as CaseResultLike
}

/**
 * A valid CandidateV3 (task W2): `makeCandidate()`'s v2 fields plus §5.4's inner block
 * (`inner: null` — no inner carton) and per-unit paperboard/corrugated split. Override any
 * field, including `inner`, for a specific test.
 */
export function makeCandidateV3(overrides?: Partial<CandidateV3>): CandidateV3 {
  const base: CandidateV3 = {
    ...makeCandidate(),
    inner: null,
    inners_per_case: 1,
    case_arrangement: { nx: 4, ny: 3, nz: 1, inner_axes: ['L', 'W', 'H'] },
    paperboard_area_per_unit_m2: 0,
    paperboard_weight_per_unit_g: 0,
    corrugated_area_per_unit_m2: 0.03405,
    corrugated_weight_per_unit_g: 16.398681,
  }
  return { ...base, ...overrides }
}

/**
 * A valid CandidateV3 with a §5.4 `inner` block populated (task W5): a 3×2×1, 6-units-per-
 * inner RTE carton on SBS 18pt inside a case holding 2 inners (`inners_per_case: 2`,
 * `units_per_case: 12`, matching the §4.4 worked check carried through a case). Override any
 * field, including nested `inner` fields, for a specific test.
 */
export function makeCandidateV3WithInner(overrides?: Partial<CandidateV3>): CandidateV3 {
  const base = makeCandidateV3({
    units_per_case: 12,
    inner: {
      inner_key: 'rte|sbs-18|3,2,1|0|301914x101914x201914',
      source: 'designed',
      arrangement: { nx: 3, ny: 2, nz: 1, product_axes: ['L', 'W', 'H'], units: 6 },
      inside_mm: { length: 301, width: 101, height: 201 },
      outside_mm: { length: 301.914, width: 101.914, height: 201.914 },
      blank_mm: { length: 820.828, height: 434.371 },
      board_area_m2: 0.356544,
      board_weight_kg: 0.141191,
      gross_weight_kg: 3.141191,
      inner_fill: 0.8,
      style: 'rte',
      board_key: 'sbs-18',
    },
    inners_per_case: 2,
    paperboard_area_per_unit_m2: 0.059424,
    paperboard_weight_per_unit_g: 23.531833,
    corrugated_area_per_unit_m2: 0.03405,
    corrugated_weight_per_unit_g: 16.398681,
  })
  return { ...base, board_weight_per_unit_g: base.corrugated_weight_per_unit_g + base.paperboard_weight_per_unit_g, ...overrides }
}

/** A CaseDesignResultV3-shaped value, with `excluded[].reason` widened to `string` (mirrors `CaseResultLike`). */
export type CaseResultV3Like = Omit<CaseDesignResultV3, 'excluded'> & { excluded: ExcludedEntryLike[] }

/** A CaseDesignResultV3 carrying the given candidates (default: one makeCandidateV3()); `excluded`
 * in `overrides` may use `makeExcludedEntry`'s widened `reason` (task W5). */
export function makeCaseResultV3(
  candidates: CandidateV3[] = [makeCandidateV3()],
  overrides?: Partial<CaseResultV3Like>,
): CaseResultV3Like {
  return makeCaseDesignResultV3({ candidates, ...overrides } as Partial<CaseDesignResultV3>) as unknown as CaseResultV3Like
}
