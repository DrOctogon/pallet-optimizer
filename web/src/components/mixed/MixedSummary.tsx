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
}

export type MixedBuildBannerProps = {
  /** R23 (criterion 8 fallback): the order's live total case count (sum of every row's qty),
   * independent of `summary.cases` — that reflects the last *built* result, this tracks edits
   * even before any build exists (or while results are stale). */
  totalCases: number
  /** Wired to `mixedStore.armBuild()` by the caller; omitted renders an inert button (mirrors
   * `MixedSummary`'s other optional-callback buttons). */
  onBuildPallets?: () => void
}

/**
 * The large-order "Build pallets" call to action (R23, criterion 8 fallback). Split out of
 * `MixedSummary` by task W9-F1 (controller ruling R29.1 — the W9 after2 shots showed this
 * banner sitting inside the dimmed `.mixed-summary-wrap.is-stale`, rendering at 0.55 opacity
 * and looking disabled even though it's the one action a large-order user needs to take next):
 * `MixedTool` now renders this as a sibling BEFORE the `is-stale`-eligible wrap, never inside
 * it, so it always reads at full contrast. Styled as the primary action in App.css (accent
 * fill, same vocabulary as the app's other "pressed"/primary buttons).
 */
export function MixedBuildBanner({ totalCases, onBuildPallets }: MixedBuildBannerProps) {
  if (totalCases <= MIXED_AUTORUN_MAX_CASES) return null
  return (
    <div className="mixed-summary-large-order" data-testid="mixed-summary-large-order">
      <p role="status">{`Large order (${totalCases.toLocaleString('en-US')} cases) — press Build pallets after editing.`}</p>
      <button type="button" onClick={onBuildPallets}>
        Build pallets
      </button>
    </div>
  )
}

/**
 * The results panel's summary area (task W5, spec §8 "Results", §8.1): the empty-order state
 * when the grid has no rows yet; otherwise the summary line, the separate-strategy sentence
 * (strategy `separate` with more than one SKU), and the top-only-pallets note.
 */
export function MixedSummary({ summary, skuCount, topOnlySkuIds, unitSystem, readOnly, onPasteRows, onDownloadTemplate }: MixedSummaryProps) {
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

  // R29.1: the large-order "Build pallets" banner moved to `MixedBuildBanner` (rendered by
  // `MixedTool` outside the dimmed wrap) — this component now only ever shows the built
  // result's own summary content, so it has nothing to render until `summary` exists.
  if (!summary) return null

  return (
    <div className="mixed-summary" data-testid="mixed-summary">
      <p data-testid="mixed-summary-line">{summaryLine(summary, unitSystem)}</p>
      {summary.strategy === 'separate' && skuCount > 1 && <p data-testid="mixed-summary-separate-note">{SEPARATE_STRATEGY_SENTENCE}</p>}
      {summary.top_only_pallets > 0 && (
        <p role="status" data-testid="mixed-summary-top-only-note">
          {topOnlyPalletsNote(summary.top_only_pallets, topOnlySkuIds)}
        </p>
      )}
    </div>
  )
}
