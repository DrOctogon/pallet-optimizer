import { MIXED_PALETTE } from '../../three/mixedScene.ts'
import type { MixedSku, PalletBuild } from '../../lib/mixedSchema.ts'

/** §8: "a build with more than 12 SKUs repeats colours and the legend says..." — the exact
 * sentence, shown verbatim; threshold matches `MIXED_PALETTE.length` (12). */
const REPEAT_NOTE = 'Colours repeat after 12 SKUs — use the labels or hover'

export type MixedLegendProps = {
  /** The currently selected build; the legend lists only ITS SKUs (§8), never the whole
   * order's SKU list. `undefined`/no cases renders nothing. */
  build: PalletBuild | undefined
  /** The order's SKUs in input order — supplies display `name` and the same input-order
   * ranking `MixedViewer3D`/`buildMixedScene` use for colour index (never recomputed here;
   * this component mirrors the same `skus.map(sku_id).filter(present)` derivation so the
   * legend's row order and colours always agree with the viewer's). */
  skus: MixedSku[]
  highlightedSku: string | null
  onHighlightChange: (skuId: string | null) => void
}

/**
 * Text-only legend (§8 accessibility: "the legend never relies on colour alone") for the
 * selected build's SKUs: a colour swatch (decorative, `aria-hidden`) plus "SKU · name ·
 * N cases" (name omitted when absent). Scrolls above 12 rows (inline, since this task owns
 * no CSS file) and shows the fixed repeat-colour note above that same threshold. Selecting a
 * row toggles it as the highlighted SKU (`onHighlightChange`); every other row is marked
 * `mixed-legend-row--dimmed` for the (separate) viewer to mirror, not applied here as an
 * opacity change itself — text stays fully legible either way.
 */
export function MixedLegend({ build, skus, highlightedSku, onHighlightChange }: MixedLegendProps) {
  if (!build || build.sku_counts.length === 0) return null

  const nameById = new Map(skus.map((s) => [s.sku_id, s.name]))
  const casesById = new Map(build.sku_counts.map((c) => [c.sku_id, c.cases]))
  const present = new Set(build.sku_counts.map((c) => c.sku_id))
  const orderedIds = skus.map((s) => s.sku_id).filter((id) => present.has(id))
  const aboveTwelve = orderedIds.length > 12

  return (
    <div className="mixed-legend" role="group" aria-label="Legend">
      {aboveTwelve && <p data-testid="mixed-legend-repeat-note">{REPEAT_NOTE}</p>}
      <ul className="mixed-legend-list" role="list" style={aboveTwelve ? { maxHeight: '18rem', overflowY: 'auto' } : undefined}>
        {orderedIds.map((skuId, i) => {
          const colorIndex = i % MIXED_PALETTE.length
          const isHighlighted = highlightedSku === skuId
          const isDimmed = highlightedSku !== null && !isHighlighted
          const cases = casesById.get(skuId) ?? 0
          const name = nameById.get(skuId)
          return (
            <li key={skuId} role="listitem" className={isDimmed ? 'mixed-legend-row mixed-legend-row--dimmed' : 'mixed-legend-row'}>
              <button
                type="button"
                data-testid={`mixed-legend-${skuId}`}
                aria-pressed={isHighlighted}
                onClick={() => onHighlightChange(isHighlighted ? null : skuId)}
              >
                <span className="mixed-legend-swatch" aria-hidden="true" style={{ backgroundColor: MIXED_PALETTE[colorIndex] }} />
                <span className="mixed-legend-text">
                  {skuId}
                  {name ? ` · ${name}` : ''} · {cases} {cases === 1 ? 'case' : 'cases'}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
