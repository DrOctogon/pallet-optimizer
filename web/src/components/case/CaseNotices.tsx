import { useCaseStore } from '../../state/caseStore.ts'
import { useSavedCases } from '../../lib/useSavedCases.ts'
import type { ApiError } from '../../lib/api.ts'
import type { CaseDesignInputs } from '../../lib/caseSchema.ts'
import type { CaseDesignResultV3, InnerSpec } from '../../lib/caseSchemaV3.ts'
import { defaultAllowances } from '../../lib/caseDefaults.ts'

/**
 * `CaseDesignResultV3`, with `excluded[].reason` widened to `string`. §11a adds the excluded
 * reason `NO_PALLET_FIT`; this component translates it (and tolerates any other future
 * reason) independently of whether it's landed in the schema's strict enum yet.
 */
export type NoticesResult = Omit<CaseDesignResultV3, 'excluded'> & {
  excluded: Array<Omit<CaseDesignResultV3['excluded'][number], 'reason'> & { reason: string }>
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

/** Strips trailing zeros from a fixed-precision numeric string (e.g. `"99.000"` → `"99"`). */
function trimTrailingZeros(s: string): string {
  if (!s.includes('.')) return s
  return s.replace(/0+$/, '').replace(/\.$/, '')
}

function fmtDim(n: number): string {
  return trimTrailingZeros(n.toFixed(3))
}

/** Inner inside dims from a Fixed entry in either basis (§9.1's `INNER_DOES_NOT_FIT` notice:
 * "the product dims next to the inner's inside dims"). Per controller ruling R2, a Fixed
 * inner's outside-basis dims become inside by subtracting 2×caliper on every axis — there is
 * no per-axis style allowance for the inner the way there is for the case. */
function innerInsideDimsFor(dims: Dims3, basis: 'inside' | 'outside', caliperMm: number): Dims3 {
  if (basis === 'inside') return dims
  return {
    length: dims.length - 2 * caliperMm,
    width: dims.width - 2 * caliperMm,
    height: dims.height - 2 * caliperMm,
  }
}

function reasonText(key: string): string {
  return FILTERED_REASON_TEXT[key] ?? EXCLUDED_REASON_TEXT[key] ?? key
}

/** Up to the 2 most common filtered/excluded reasons, in plain words (§8/§9.1: "nothing ranked"). */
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

/** §9.1: "Let the tool design the inner" — switches the inner's own sizing to Designed,
 * keeping the rest of the inner spec (style, board, clearance) and the product unchanged. */
function switchToDesignedInner(inner: InnerSpec, onDesignInner?: () => void) {
  if (onDesignInner) {
    onDesignInner()
    return
  }
  useCaseStore.getState().setInner({ ...inner, sizing: { kind: 'designed', units_per_inner: [6] } })
}

type CaseNoticesProps = {
  result: NoticesResult | null | undefined
  error?: ApiError | null
  mode: CaseNoticesMode
  onSwitchToSearch?: () => void
  onSwitchToFixed?: () => void
  onOpenLimits?: () => void
  /** §9.1 "Let the tool design the inner" override (mirrors `onSwitchToSearch`'s pattern). */
  onDesignInner?: () => void
}

/**
 * The §9.1 empty/no-fit/too-large states for the Case Designer results area (W5): Fixed
 * inner's `INNER_DOES_NOT_FIT`, Fixed case's `PRODUCT_DOES_NOT_FIT`, "nothing ranked"
 * (search/library, including a Designed inner), the Designed-inner-over-the-cap 422 on
 * `["inner","sizing"]`, the 422-on-`sizing` search-too-large message, and My cases' empty
 * library. Renders nothing once candidates exist (and no cap error is pending). `CandidateTable`
 * carries the table itself; this is only the replacement/supplementary message shown around it.
 */
export function CaseNotices({ result, error, mode, onSwitchToSearch, onSwitchToFixed, onOpenLimits, onDesignInner }: CaseNoticesProps) {
  const { data: savedCases } = useSavedCases()
  const product = useCaseStore((s) => s.inputs.product)
  const sizing = useCaseStore((s) => s.inputs.sizing)
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const inner = useCaseStore((s) => s.inputs.inner)
  const innerSizingCapError = useCaseStore((s) => s.fieldErrors['inner.sizing'])

  if (isSizingTooLargeError(error)) {
    return (
      <div className="case-notice case-notice-warning" data-testid="notice-search-too-large">
        <p>This search would check over 20,000 case shapes; narrow the counts.</p>
      </div>
    )
  }

  // §9.1: "Designed inner over the cap (422 on ["inner","sizing"]): inline under the
  // units-per-inner and inners-per-case fields ... linked to each field with
  // aria-describedby." `fieldErrors["inner.sizing"]` already carries the exact backend
  // message (useCaseDesign.ts strips the pydantic prefix). `InnerCartonSection.tsx`'s
  // "Units per inner" field and `CaseInputPanel.tsx`'s "Inners per case" field each render
  // this same message inline under themselves (their own `id`s, their own
  // `aria-describedby`), so the requirement is met at both inputs. This standalone notice
  // stays as a fallback for layouts where neither input is mounted (e.g. Compare/Pallet
  // views) so the error is never silently dropped.
  if (innerSizingCapError) {
    return (
      <div className="case-notice case-notice-warning" data-testid="notice-inner-sizing-cap">
        <p id="inner-sizing-cap" role="alert">
          {innerSizingCapError}
        </p>
      </div>
    )
  }

  if (inner && inner.sizing.kind === 'fixed' && result?.meta.reason === 'INNER_DOES_NOT_FIT') {
    const dims = inner.sizing.dims_mm
    const insideDims = innerInsideDimsFor(dims, inner.sizing.basis, inner.board.caliper_mm)
    return (
      <div className="case-notice" data-testid="notice-inner-does-not-fit">
        <p>This product doesn&apos;t fit inside the inner carton you entered.</p>
        <p>
          Product: {product.length_mm} × {product.width_mm} × {product.height_mm} mm
        </p>
        <p>
          Inner inside dims: {fmtDim(insideDims.length)} × {fmtDim(insideDims.width)} × {fmtDim(insideDims.height)} mm
        </p>
        <button type="button" onClick={() => switchToDesignedInner(inner, onDesignInner)}>
          Let the tool design the inner
        </button>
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
