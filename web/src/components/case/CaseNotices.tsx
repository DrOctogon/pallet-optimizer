import { useCaseStore } from '../../state/caseStore.ts'
import { useSavedCases } from '../../lib/useSavedCases.ts'
import type { ApiError } from '../../lib/api.ts'
import type { CaseDesignResult, CaseDesignInputs } from '../../lib/caseSchema.ts'
import { defaultAllowances } from '../../lib/caseDefaults.ts'

/**
 * `CaseDesignResult`, with `excluded[].reason` widened to `string`. §11a adds the excluded
 * reason `NO_PALLET_FIT`; a parallel web task adds it to `caseSchema.ts`'s strict enum, but this
 * component must translate it (and tolerate any other future reason) even before that lands.
 */
export type NoticesResult = Omit<CaseDesignResult, 'excluded'> & {
  excluded: Array<Omit<CaseDesignResult['excluded'][number], 'reason'> & { reason: string }>
}

export type CaseNoticesMode = 'search' | 'fixed' | 'library'

const FILTERED_REASON_TEXT: Record<string, string> = {
  OVER_MAX_INSIDE: 'too large for the selected limits',
  OVER_ASPECT_RATIO: 'too elongated for the max aspect ratio',
  OVER_MAX_GROSS: 'too heavy for the case gross weight limit',
  NO_ALLOWED_CASE_UPRIGHT: 'no allowed case orientation matches your upright rules',
}

const EXCLUDED_REASON_TEXT: Record<string, string> = {
  PALLET_PROBLEM_TOO_LARGE: 'too large for the selected pallet',
  // §11a: a pallet-solved candidate with no pallet solution. Translated here ahead of the
  // schema enum landing (see `NoticesResult`'s note).
  NO_PALLET_FIT: "doesn't fit on the selected pallet",
}

type Dims3 = { length: number; width: number; height: number }

/** Case inside dims from a fixed size entered in either basis (§8: the `PRODUCT_DOES_NOT_FIT`
 * notice must compare the product against the case's *inside* dims). `basis === 'inside'`
 * dims are already inside; `basis === 'outside'` subtracts each axis's allowance × caliper
 * (allowances null → the style's default, `caseDefaults.defaultAllowances`). */
function insideDimsFor(dims: Dims3, basis: 'inside' | 'outside', caseSpec: CaseDesignInputs['case']): Dims3 {
  if (basis === 'inside') return dims
  const allowances = caseSpec.allowances ?? defaultAllowances(caseSpec.style)
  const caliper = caseSpec.board.caliper_mm
  return {
    length: dims.length - allowances.length_t * caliper,
    width: dims.width - allowances.width_t * caliper,
    height: dims.height - allowances.height_t * caliper,
  }
}

function reasonText(key: string): string {
  return FILTERED_REASON_TEXT[key] ?? EXCLUDED_REASON_TEXT[key] ?? key
}

/** Up to the 2 most common filtered/excluded reasons, in plain words (§8: "nothing ranked"). */
function topReasons(result: NoticesResult): string[] {
  const counts: Record<string, number> = { ...result.meta.filtered }
  for (const e of result.excluded) counts[e.reason] = (counts[e.reason] ?? 0) + 1
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 2)
    .map(([key]) => reasonText(key))
}

/** Detects the 422-on-`sizing` "search too large" error (§8), mirroring `CaseInputPanel`'s inline check. */
function isSizingTooLargeError(error: ApiError | null | undefined): boolean {
  if (!error || error.status !== 422) return false
  const body = error.body as { detail?: Array<{ loc?: unknown[] }> } | null
  return body?.detail?.some((d) => Array.isArray(d.loc) && d.loc.includes('sizing')) ?? false
}

function switchToSearch(onSwitchToSearch?: () => void) {
  if (onSwitchToSearch) {
    onSwitchToSearch()
    return
  }
  useCaseStore.getState().patchInputs({ sizing: { kind: 'search', counts: [12] } })
}

function switchToFixed(onSwitchToFixed?: () => void) {
  if (onSwitchToFixed) {
    onSwitchToFixed()
    return
  }
  useCaseStore.getState().patchInputs({ sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 100, width: 100, height: 100 } } })
}

type CaseNoticesProps = {
  result: NoticesResult | null | undefined
  error?: ApiError | null
  mode: CaseNoticesMode
  onSwitchToSearch?: () => void
  onSwitchToFixed?: () => void
  onOpenLimits?: () => void
}

/**
 * The four §8 empty/no-fit states for the Case Designer results area (W5): Fixed's
 * `PRODUCT_DOES_NOT_FIT`, "nothing ranked" (search/library), the 422-on-`sizing` search-too-large
 * message, and My cases' empty library. Renders nothing once candidates exist. `CandidateTable`
 * carries the table itself; this is only the replacement message shown in its place.
 */
export function CaseNotices({ result, error, mode, onSwitchToSearch, onSwitchToFixed, onOpenLimits }: CaseNoticesProps) {
  const { data: savedCases } = useSavedCases()
  const product = useCaseStore((s) => s.inputs.product)
  const sizing = useCaseStore((s) => s.inputs.sizing)
  const caseSpec = useCaseStore((s) => s.inputs.case)

  if (isSizingTooLargeError(error)) {
    return (
      <div className="case-notice case-notice-warning" data-testid="notice-search-too-large">
        <p>This search would check over 20,000 case shapes; narrow the counts.</p>
      </div>
    )
  }

  if (mode === 'fixed' && result?.meta.reason === 'PRODUCT_DOES_NOT_FIT') {
    const caseDims = sizing.kind === 'fixed' ? sizing.dims_mm : null
    const insideDims = sizing.kind === 'fixed' && caseDims ? insideDimsFor(caseDims, sizing.basis, caseSpec) : null
    return (
      <div className="case-notice" data-testid="notice-product-does-not-fit">
        <p>This product doesn&apos;t fit inside the case you entered.</p>
        <p>
          Product: {product.length_mm} × {product.width_mm} × {product.height_mm} mm
        </p>
        {insideDims && (
          <p>
            Case inside dims: {insideDims.length} × {insideDims.width} × {insideDims.height} mm
          </p>
        )}
        <button type="button" onClick={() => switchToSearch(onSwitchToSearch)}>
          Switch to Search
        </button>
      </div>
    )
  }

  if (mode === 'library' && savedCases !== undefined && savedCases.length === 0) {
    return (
      <div className="case-notice" data-testid="notice-empty-library">
        <p>You haven&apos;t saved any cases yet.</p>
        <button type="button" onClick={() => switchToSearch(onSwitchToSearch)}>
          Search
        </button>
        <button type="button" onClick={() => switchToFixed(onSwitchToFixed)}>
          Fixed
        </button>
      </div>
    )
  }

  if (result && result.candidates.length === 0) {
    const reasons = topReasons(result)
    const count = result.meta.distinct_candidates
    return (
      <div className="case-notice" data-testid="notice-nothing-ranked">
        <p>
          {count} candidate{count === 1 ? '' : 's'} found, but none made it through{reasons.length > 0 ? `: ${reasons.join(', ')}` : '.'}
        </p>
        <button type="button" onClick={() => onOpenLimits?.()}>
          Open Limits
        </button>
      </div>
    )
  }

  return null
}
