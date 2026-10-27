import type { UnitSystem } from '../../lib/schema.ts'
import { EMPTY_ORDER_MESSAGE, SEPARATE_STRATEGY_SENTENCE, summaryLine, topOnlyPalletsNote } from '../../lib/mixedText.ts'
import { MIXED_AUTORUN_MAX_CASES } from '../../lib/mixedDefaults.ts'

export type MixedSummaryFields = {
  pallets: number
  builds: number
  cases: number
  lower_bound: { value: number }
  volume_used_frac: number
  mixed_layers: number
  strategy: 'separate' | 'mixed'
  top_only_pallets: number
}

export type MixedSummaryProps = {
  /** `undefined` while there's no current result yet (store validity pending/invalid/loading);
   * `MixedSummary` then renders nothing — `MixedNotices` owns the error/loading states. */
  summary: MixedSummaryFields | undefined
  /** The order's current SKU count (`rows.length`), independent of `summary`: drives the §8.1
   * empty-order state and the "more than one SKU" condition on the separate-strategy sentence. */
  skuCount: number
  /** SKU ids with `top_only: true` in the current order, input order (§8.1's "SKUs …" list). */
  topOnlySkuIds: string[]
  unitSystem: UnitSystem
  /** R20 (W6-F1 concern, fixed in W7): in a read-only shared view every edit affordance must
   * be removed, not just inert — so the empty-state Paste/Template buttons aren't rendered
   * at all when `readOnly`, rather than rendered with a withheld/no-op callback. */
  readOnly?: boolean
  /** Empty-state actions (§8.1): wired by the caller to the order grid's own Paste/Import
   * dialog and template download (mirrors `CaseNotices`' optional-callback buttons — this
   * component owns no grid state of its own). Omitted renders disabled-looking inert buttons. */
  onPasteRows?: () => void
  onDownloadTemplate?: () => void
  /** R23 (criterion 8 fallback): the order's live total case count (sum of every row's qty),
   * independent of `summary.cases` — that reflects the last *built* result, this tracks edits
   * even before any build exists (or while results are stale). Defaults to 0 so every existing
   * caller that doesn't pass it keeps today's behaviour unchanged. */
  totalCases?: number
  /** Wired to `mixedStore.armBuild()` by the caller; omitted renders an inert button (mirrors
   * this component's other optional-callback buttons). */
  onBuildPallets?: () => void
}

/**
 * The results panel's summary area (task W5, spec §8 "Results", §8.1): the empty-order state
 * when the grid has no rows yet; otherwise the summary line, the separate-strategy sentence
 * (strategy `separate` with more than one SKU), and the top-only-pallets note.
 */
export function MixedSummary({
  summary,
  skuCount,
  topOnlySkuIds,
  unitSystem,
  readOnly,
  totalCases = 0,
  onPasteRows,
  onDownloadTemplate,
  onBuildPallets,
}: MixedSummaryProps) {
  if (skuCount === 0) {
    return (
      <div className="mixed-summary mixed-summary-empty" data-testid="mixed-summary-empty">
        <p>{EMPTY_ORDER_MESSAGE}</p>
        {!readOnly && (
          <>
            <button type="button" onClick={onPasteRows}>
              Paste rows
            </button>
            <button type="button" onClick={onDownloadTemplate}>
              Download template
            </button>
          </>
        )}
      </div>
    )
  }

  // R23 (criterion 8 fallback): above the threshold the results area shows a "Build pallets"
  // button and case-count sentence — even before any build exists (no `summary` yet), so a
  // large order never silently sits with nothing in the results area waiting for a debounce
  // that will never fire.
  const isLargeOrder = totalCases > MIXED_AUTORUN_MAX_CASES

  if (!summary && !isLargeOrder) return null

  return (
    <div className="mixed-summary" data-testid="mixed-summary">
      {isLargeOrder && (
        <div className="mixed-summary-large-order" data-testid="mixed-summary-large-order">
          <p role="status">{`Large order (${totalCases.toLocaleString('en-US')} cases) — press Build pallets after editing.`}</p>
          <button type="button" onClick={onBuildPallets}>
            Build pallets
          </button>
        </div>
      )}
      {summary && (
        <>
          <p data-testid="mixed-summary-line">{summaryLine(summary, unitSystem)}</p>
          {summary.strategy === 'separate' && skuCount > 1 && <p data-testid="mixed-summary-separate-note">{SEPARATE_STRATEGY_SENTENCE}</p>}
          {summary.top_only_pallets > 0 && (
            <p role="status" data-testid="mixed-summary-top-only-note">
              {topOnlyPalletsNote(summary.top_only_pallets, topOnlySkuIds)}
            </p>
          )}
        </>
      )}
    </div>
  )
}
