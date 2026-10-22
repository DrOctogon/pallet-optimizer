import { useAppStore } from '../state/store.ts'
import { formatLength, formatPercent, formatWeight } from '../lib/units.ts'
import type { Solution, SolveResult } from '../lib/schema.ts'
import { FAMILY_LABELS, STACK_LABELS } from './SolutionTable.tsx'

/**
 * Comparison strip (§8): up to 3 solutions picked via the table's compare checkboxes,
 * shown as cards with the key metrics and a click-to-view link that selects the
 * solution. Renders nothing when no solutions are being compared.
 */
export function CompareStrip({ result }: { result: SolveResult }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const compareKeys = useAppStore((s) => s.compareKeys)
  const select = useAppStore((s) => s.select)

  const bySolutionKey = new Map(result.solutions.map((s) => [s.solution_key, s]))
  const items = compareKeys.map((k) => bySolutionKey.get(k)).filter((s): s is Solution => s !== undefined)

  if (items.length === 0) return null

  return (
    <div className="compare-strip" role="group" aria-label="Compare solutions">
      {items.map((s) => (
        <div key={s.solution_key} className="compare-card" data-testid={`compare-card-${s.solution_key}`}>
          <button type="button" onClick={() => select(s.solution_key)}>
            View
          </button>
          <dl>
            <dt>Cases/pallet</dt>
            <dd>{s.cases_per_pallet}</dd>
            <dt>Cases/layer</dt>
            <dd>{s.cases_per_layer}</dd>
            <dt>Layers</dt>
            <dd>{s.layers}</dd>
            <dt>Height</dt>
            <dd>{formatLength(s.load_height_mm, unitSystem)}</dd>
            <dt>Gross weight</dt>
            <dd>{formatWeight(s.gross_weight_kg, unitSystem)}</dd>
            <dt>Cube %</dt>
            <dd>{formatPercent(s.cube_efficiency)}</dd>
            <dt>Max overhang</dt>
            {/* overhang_mm is SIGNED (spec §5.4: negative = load sits inside the pallet
                edge); user-facing display clamps to 0 so an underhanging load never
                shows a negative "overhang". */}
            <dd>{formatLength(Math.max(0, s.overhang_mm.length, s.overhang_mm.width), unitSystem)}</dd>
            <dt>Max underhang</dt>
            <dd>{formatLength(Math.max(s.underhang_mm.length, s.underhang_mm.width), unitSystem)}</dd>
            <dt>Pattern</dt>
            <dd>{FAMILY_LABELS[s.family]}</dd>
            <dt>Stack</dt>
            <dd>{STACK_LABELS[s.stack_mode]}</dd>
          </dl>
        </div>
      ))}
    </div>
  )
}
