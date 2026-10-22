import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { formatPercent, formatWeight } from '../../lib/units.ts'
import type { CaseDesignResult, Candidate } from '../../lib/caseSchema.ts'

/** The slice of `CaseDesignResult` this card strip reads (mirrors `CandidateTable`'s). */
export type CaseResultForCompare = Pick<CaseDesignResult, 'schema_version' | 'solver_version' | 'candidates' | 'meta'>

/**
 * Candidate comparison strip (W5, §8): up to 3 candidates picked via the table's compare
 * checkboxes, shown as cards with the key metrics and a click-to-view link that selects the
 * candidate. Mirrors slice 1's `CompareStrip`. Renders nothing when none are being compared.
 */
export function CandidateCompare({ result }: { result: CaseResultForCompare }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const compareKeys = useCaseStore((s) => s.compareKeys)
  const select = useCaseStore((s) => s.select)

  const byKey = new Map(result.candidates.map((c) => [c.candidate_key, c]))
  const items = compareKeys.map((k) => byKey.get(k)).filter((c): c is Candidate => c !== undefined)

  if (items.length === 0) return null

  return (
    <div className="candidate-compare" role="group" aria-label="Compare candidates">
      {items.map((c) => (
        <div key={c.candidate_key} className="compare-card" data-testid={`candidate-compare-card-${c.candidate_key}`}>
          <button type="button" onClick={() => select(c.candidate_key)}>
            View
          </button>
          <dl>
            <dt>Rank</dt>
            <dd>{c.rank}</dd>
            <dt>Units/case</dt>
            <dd>{c.units_per_case}</dd>
            <dt>Units/pallet</dt>
            <dd>{c.units_per_pallet.toLocaleString('en-US')}</dd>
            <dt>Case fill</dt>
            <dd>{formatPercent(c.case_fill)}</dd>
            <dt>Pallet fill</dt>
            <dd>{formatPercent(c.pallet.cube_efficiency)}</dd>
            <dt>Gross weight</dt>
            <dd>{formatWeight(c.gross_weight_kg, unitSystem)}</dd>
          </dl>
        </div>
      ))}
    </div>
  )
}
