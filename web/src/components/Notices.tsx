import type { ReactNode } from 'react'
import type { ApiError } from '../lib/api.ts'
import type { SolveResult } from '../lib/schema.ts'
import { UPRIGHT_LABELS } from './SolutionTable.tsx'

type InfeasibleEntry = SolveResult['meta']['infeasible'][number]

const REASON_TEXT: Record<InfeasibleEntry['reason'], string> = {
  NO_FIT: "The case doesn't fit on the pallet in this orientation (even with the allowed overhang).",
  CASE_TOO_TALL: 'The case is taller than the space allowed above the pallet.',
  LAYER_TOO_HEAVY: 'A single full layer would exceed the weight limit.',
  ALL_HIDDEN_BY_UNDERHANG: 'Every arrangement was hidden by the underhang limit.',
}

function focusUnderhangInput() {
  document.getElementById('limit-underhang-length')?.focus()
}

/**
 * Notices (§8): the API-error banner, the hidden-by-underhang count with a jump-to-input
 * button, the search-incomplete warning, and (when the solver found zero solutions)
 * plain-words infeasible reasons per orientation.
 */
export function Notices({ result, error }: { result: SolveResult | undefined; error: ApiError | null }) {
  if (error) {
    return (
      <div className="notices">
        <p role="alert">Couldn't calculate: {error.message}</p>
      </div>
    )
  }

  if (!result) return null

  const notices: ReactNode[] = []

  if (result.meta.hidden_by_underhang > 0) {
    notices.push(
      <p key="hidden-by-underhang" role="status">
        {result.meta.hidden_by_underhang} solutions hidden by the underhang limit.{' '}
        <button type="button" onClick={focusUnderhangInput}>
          Adjust underhang
        </button>
      </p>,
    )
  }

  if (!result.meta.search_complete) {
    notices.push(
      <p key="search-incomplete" role="status">
        Some patterns hit the search limit, so a better arrangement may exist.
      </p>,
    )
  }

  if (result.solutions.length === 0 && result.meta.infeasible.length > 0) {
    notices.push(
      <ul key="infeasible" aria-label="Why no solutions were found">
        {result.meta.infeasible.map((entry, i) => (
          <li key={`${entry.upright}-${entry.reason}-${i}`}>
            {UPRIGHT_LABELS[entry.upright]}: {REASON_TEXT[entry.reason]}
          </li>
        ))}
      </ul>,
    )
  }

  if (notices.length === 0) return null

  return <div className="notices">{notices}</div>
}
