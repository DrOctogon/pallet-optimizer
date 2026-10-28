import type { MixedSku, PalletBuild } from '../../lib/mixedSchema.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { useMixedStore } from '../../state/mixedStore.ts'
import { buildCopiesNote, layerLine, loadCentreLine, overLimitNote } from '../../lib/mixedText.ts'
import type { LayerLineEntry } from '../../lib/mixedText.ts'

/** A layer's placements grouped into per-SKU counts, in the order's own input order (same
 * convention as `MixedLegend`'s `skus.map(sku_id).filter(present)`), not placement emission
 * order — §8's "3 × B, 1 × C" lists each distinct SKU once with its total count. */
function layerEntries(layer: PalletBuild['layers'][number], skuOrder: string[]): LayerLineEntry[] {
  const counts = new Map<string, number>()
  for (const p of layer.placements) counts.set(p.sku_id, (counts.get(p.sku_id) ?? 0) + 1)
  return skuOrder.filter((id) => counts.has(id)).map((id) => ({ sku_id: id, count: counts.get(id)! }))
}

export type BuildListProps = {
  /** The currently selected build; `undefined` renders nothing (mirrors `MixedLegend`). */
  build: PalletBuild | undefined
  /** The order's SKUs in input order — supplies both the per-layer grouping order and a
   * full/partial layer's canonical L × W × H dims (never the placement's own, possibly
   * rotated, dx/dy/dz — §4.3: a placement may be turned 90° in-plane). */
  skus: MixedSku[]
  unitSystem: UnitSystem
}

/**
 * The build list (task W5, spec §8 "Build list"): the build's copies note, then every layer
 * bottom-up as a clickable line ("Layer N · Kind · counts (dims)"). Clicking a line is the
 * §8 "select layer + top view" action — it calls `useMixedStore`'s `selectLayerTopView`
 * directly (same direct-store-access pattern `OrderGrid.tsx` uses), setting the layer slider
 * to show exactly that many layers from the deck up and switching to the top-down camera.
 */
export function BuildList({ build, skus, unitSystem }: BuildListProps) {
  const selectLayerTopView = useMixedStore((s) => s.selectLayerTopView)

  if (!build) return null

  const skuOrder = skus.map((s) => s.sku_id)
  const dimsById = new Map(skus.map((s) => [s.sku_id, { length_mm: s.length_mm, width_mm: s.width_mm, height_mm: s.height_mm }]))

  return (
    <div className="build-list" data-testid={`build-list-${build.build_id}`}>
      <p data-testid="build-list-copies">{buildCopiesNote(build.build_id, build.copies)}</p>
      {/* B8 (task W13): "Load centre: N mm off centre" — one line per build, right under the
          copies note, independent of whether a limit is configured (cog_offset_mm is always
          present; the over-limit warning styling itself lives on the build table's own
          column, not here). */}
      <p className="build-list-load-centre" data-testid="build-list-load-centre">
        {loadCentreLine(build.cog_offset_mm, unitSystem)}
        {build.cog_within_limit === false && ` — ${overLimitNote(build.cog_within_limit, build.layers.length)}`}
      </p>
      <ul role="list">
        {build.layers.map((layer) => {
          const entries = layerEntries(layer, skuOrder)
          const dims = (layer.kind === 'full' || layer.kind === 'partial') && entries.length === 1 ? dimsById.get(entries[0]!.sku_id) : undefined
          const text = layerLine(layer.index, layer.kind, entries, unitSystem, dims)
          return (
            <li key={layer.index} role="listitem">
              <button type="button" onClick={() => selectLayerTopView(layer.index)}>
                {text}
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
