import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { formatPercent, formatWeight, gToOz } from '../../lib/units.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import type { CaseDesignResultV3, CandidateV3 } from '../../lib/caseSchemaV3.ts'

/** The slice of `CaseDesignResultV3` this card strip reads (mirrors `CandidateTable`'s). */
export type CaseResultForCompare = Pick<CaseDesignResultV3, 'schema_version' | 'solver_version' | 'candidates' | 'meta'>

function formatBoardWeightPerUnit(g: number, u: UnitSystem): string {
  return u === 'imperial' ? `${gToOz(g).toFixed(2)} oz` : `${g.toFixed(1)} g`
}

/**
 * Candidate comparison strip (W5, §9): up to 3 candidates picked via the table's compare
 * checkboxes, shown as cards with the key metrics (plus the inner fields when the candidate
 * has an inner — "Compare: gains the inner fields") and a click-to-view link that selects the
 * candidate. Mirrors slice 1's `CompareStrip`. Renders nothing when none are being compared.
 */
export function CandidateCompare({ result }: { result: CaseResultForCompare }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const compareKeys = useCaseStore((s) => s.compareKeys)
  const select = useCaseStore((s) => s.select)

  const byKey = new Map(result.candidates.map((c) => [c.candidate_key, c]))
  const items = compareKeys.map((k) => byKey.get(k)).filter((c): c is CandidateV3 => c !== undefined)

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
            {c.inner && (
              <>
                <dt>Units/inner</dt>
                <dd>{c.inner.arrangement.units}</dd>
                <dt>Paperboard/unit</dt>
                <dd>{formatBoardWeightPerUnit(c.paperboard_weight_per_unit_g, unitSystem)}</dd>
              </>
            )}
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
