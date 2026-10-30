import type { PalletBuild } from '../../lib/mixedSchema.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { formatLength, formatWeight } from '../../lib/units.ts'
import { overLimitNote } from '../../lib/mixedText.ts'

const SKU_PREVIEW_COUNT = 3

/** "X, Y, T" (≤3 SKUs) or "A, B, C +2" (more) — §8 "SKUs (top 3 + \"+N\")", in the build's own
 * `sku_counts` order (already input order, per spec §4.2). */
function skusCellText(build: PalletBuild): string {
  const ids = build.sku_counts.map((c) => c.sku_id)
  const shown = ids.slice(0, SKU_PREVIEW_COUNT)
  const extra = ids.length - shown.length
  return extra > 0 ? `${shown.join(', ')} +${extra}` : shown.join(', ')
}

export type BuildTableProps = {
  builds: PalletBuild[]
  selectedBuildId: string | null
  onSelectBuild: (id: string) => void
  /** §8/§9: a per-row "PDF of this build" action (needed once an order has more than 60
   * builds); W6 wires this to the real report download. Omitted hides nothing — the button
   * still renders, just inert, mirroring `MixedSummary`'s optional-callback buttons. */
  onPdfBuild?: (buildId: string) => void
  unitSystem: UnitSystem
  /** R35/W-I1: disables the per-build PDF button while the results on screen aren't current
   * for the order (the large-order stale state) — the same rule `MixedActions`'s top-bar
   * PDF/Share/PNG already apply. Defaults to `true` (never defaults to `false` for a real
   * caller: `MixedTool` always forwards its own `isCurrent`) so existing call sites without
   * this prop keep the button enabled. */
  isCurrent?: boolean
}

/**
 * The build table (task W5, spec §8 "Results"): Build, Copies, Layers, Height, Gross, SKUs
 * (top 3 + "+N") per build, plus a "PDF of this build" row action. Selecting a build's row
 * drives the 3D and the build list (via `onSelectBuild`, wired by the caller).
 */
export function BuildTable({ builds, selectedBuildId, onSelectBuild, onPdfBuild, unitSystem, isCurrent = true }: BuildTableProps) {
  return (
    // One real table inside a scroll wrapper, so header and body share one column grid.
    <div className="build-table-scroll">
    <table className="build-table" data-testid="build-table">
      <thead>
        <tr>
          <th>Build</th>
          <th>Copies</th>
          <th>Layers</th>
          <th>Height</th>
          <th>Gross</th>
          <th>Off-centre</th>
          <th>SKUs</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        {builds.map((build) => {
          const isSelected = selectedBuildId === build.build_id
          const isOverLimit = build.cog_within_limit === false
          return (
            <tr key={build.build_id} data-testid={`build-row-${build.build_id}`}>
              <td>
                <button type="button" aria-pressed={isSelected} aria-label={`Select build ${build.build_id}`} onClick={() => onSelectBuild(build.build_id)}>
                  {build.build_id}
                </button>
              </td>
              <td>{build.copies}</td>
              <td>{build.layers.length}</td>
              <td>{formatLength(build.load_height_mm, unitSystem)}</td>
              <td>{formatWeight(build.gross_weight_kg, unitSystem)}</td>
              {/* B8: a warning style and "over limit" text only when cog_within_limit is
                  explicitly false — null (no limit set) and true (within limit) render just
                  the formatted offset. */}
              <td data-testid={`build-off-centre-${build.build_id}`} className={isOverLimit ? 'build-table-off-centre over-limit' : 'build-table-off-centre'}>
                {formatLength(build.cog_offset_mm, unitSystem)}
                {isOverLimit && ` · ${overLimitNote(build.cog_within_limit, build.layers.length)}`}
              </td>
              <td>{skusCellText(build)}</td>
              <td>
                <button type="button" aria-label={`PDF of this build (${build.build_id})`} disabled={!isCurrent} onClick={() => onPdfBuild?.(build.build_id)}>
                  PDF of this build
                </button>
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
    </div>
  )
}
