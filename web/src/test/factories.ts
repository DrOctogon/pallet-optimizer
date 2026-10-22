import type { Solution, SolveResult } from '../lib/schema.ts'
import type { CaseDesignResult } from '../lib/caseSchema.ts'

/** A valid, 2-case single-layer column solution; override any field for a specific test. */
export function makeSolution(overrides?: Partial<Solution>): Solution {
  const base: Solution = {
    solution_key: 'H|column|column',
    upright: 'H',
    family: 'column',
    stack_mode: 'column',
    interlock_transform: null,
    cases_per_layer: 2,
    layers: 1,
    cases_per_pallet: 2,
    load_length_mm: 812.8,
    load_width_mm: 304.8,
    load_height_mm: 406.4,
    gross_weight_kg: 41.75806428,
    overhang_mm: { length: 0, width: 0 },
    underhang_mm: { length: 0, width: 0 },
    area_efficiency: 1,
    cube_efficiency: 0.5,
    bridging_ratio: 0,
    limiting_factor: 'height',
    layer_upper_bound: 2,
    proven_optimal: true,
    layer_a: [
      { x_mm: 0, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 },
      { x_mm: 406.4, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 },
    ],
    layer_b: null,
    layer_sequence: ['A'],
  }
  return { ...base, ...overrides }
}

/** A valid SolveResult wrapping the given solutions (default: one makeSolution()). */
export function makeResult(solutions: Solution[] = [makeSolution()], meta?: Partial<SolveResult['meta']>): SolveResult {
  return {
    schema_version: 1,
    solver_version: '0.1.0',
    solutions,
    meta: {
      search_complete: true,
      hidden_by_underhang: 0,
      infeasible: [],
      timings_ms: { total: 0 },
      ...meta,
    },
  }
}

/** A valid, empty-candidates CaseDesignResult; override any field for a specific test. */
export function makeCaseDesignResult(overrides?: Partial<CaseDesignResult>): CaseDesignResult {
  const base: CaseDesignResult = {
    schema_version: 2,
    solver_version: '0.1.0',
    candidates: [],
    excluded: [],
    meta: {
      search_complete: true,
      raw_candidates: 0,
      distinct_candidates: 0,
      duplicates: 0,
      solved: 0,
      excluded_total: 0,
      not_solved: 0,
      best_unsolved_bound: null,
      pool_degraded: false,
      filtered: {},
      reason: null,
      timings_ms: { total: 0 },
    },
  }
  return { ...base, ...overrides }
}
