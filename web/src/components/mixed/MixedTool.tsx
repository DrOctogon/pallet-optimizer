import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMixedStore } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'
import { useMixedPallet } from '../../lib/useMixedPallet.ts'
import { postMixedReport } from '../../lib/mixedApi.ts'
import { templateCsv } from '../../lib/orderCsv.ts'
import { triggerDownload } from '../../lib/download.ts'
import { canonicalMm, formatInputLength, formatInputWeight, parseLength, parseWeight } from '../../lib/units.ts'
import { FALLBACK_PALLETS } from '../../lib/defaults.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { STALE_RESULTS_MESSAGE } from '../../lib/mixedText.ts'
import { OrderGrid } from './OrderGrid.tsx'
import { OrderImportDialog } from './OrderImportDialog.tsx'
import { MixedBuildBanner, MixedSummary } from './MixedSummary.tsx'
import { BuildTable } from './BuildTable.tsx'
import { BuildList } from './BuildList.tsx'
import { MixedViewer3D } from './MixedViewer3D.tsx'
import { MixedLegend } from './MixedLegend.tsx'
import { UnplaceableBanner } from './UnplaceableBanner.tsx'
import { MixedNotices } from './MixedNotices.tsx'
import { LongSearchNotice } from '../case/LongSearchNotice.tsx'
import { FreightPanel } from '../shipping/FreightPanel.tsx'
import { mixedBuildHandlingUnit, mixedParcelPackages } from '../../lib/freightUnits.ts'

/** R23: a value no real `project`/`shared` identity can ever equal, so the very first render's
 * comparison in `MixedTool`'s "build once on open" effect always counts as a transition (a
 * direct navigation to a share/project URL has already set `project`/`shared` before this
 * component's first render — there is no earlier "null" render to diff against). */
const LOAD_IDENTITY_SENTINEL = Symbol('mixed-tool-load-identity-sentinel')

/**
 * A single pallet/limit numeric field (length or weight), self-contained in this file (not
 * `useNumberField`, which is hardwired to `useAppStore`/`useCaseStore`'s two field-error
 * bookkeeping stores — seams §3.6/review note: a third store needs its own equivalent, and
 * `mixedStore.ts`'s already-generic `fieldErrors`/`setFieldError` (built for the order grid's
 * own per-row errors) is the obvious home rather than widening `useNumberField`'s `store`
 * union, which W6's brief doesn't licence). Mirrors `useNumberField`'s resync-on-canonical-
 * change and reformat-on-blur behaviour.
 */
function useMixedNumberField(opts: {
  path: string
  canonical: number
  unitSystem: UnitSystem
  format: (v: number, u: UnitSystem) => string
  parse: (text: string, u: UnitSystem) => number | null
  onValid: (v: number) => void
}) {
  const { path, canonical, unitSystem, format, parse, onValid } = opts
  const fieldErrors = useMixedStore((s) => s.fieldErrors)
  const setFieldError = useMixedStore((s) => s.setFieldError)
  const [text, setText] = useState(() => format(canonical, unitSystem))
  const lastCanonicalRef = useRef(canonical)
  const lastUnitRef = useRef(unitSystem)

  useEffect(() => {
    if (canonical !== lastCanonicalRef.current || unitSystem !== lastUnitRef.current) {
      setText(format(canonical, unitSystem))
      lastCanonicalRef.current = canonical
      lastUnitRef.current = unitSystem
      setFieldError(path, null)
    }
  }, [canonical, unitSystem, format, path, setFieldError])

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const v = parse(raw, unitSystem)
    if (v === null) {
      setFieldError(path, 'Enter a positive number')
      return
    }
    setFieldError(path, null)
    lastCanonicalRef.current = v
    onValid(v)
  }

  function onBlur() {
    const v = parse(text, unitSystem)
    if (v !== null) setText(format(v, unitSystem))
  }

  return { text, onChange, onBlur, error: fieldErrors[path] }
}

const MM_PER_IN = 25.4
const PLAIN_NUMBER_RE = /^-?\d+(\.\d+)?$/
const MAX_COG_OFFSET_ERROR = 'Enter 0 or more, or leave blank for no limit.'

/**
 * B8/criterion 6: the "Max off-centre" field's own parser — blank means "no limit" (`null`),
 * `0` and any positive number are valid (B2: `ge=0`, so a limit of exactly centred is a real
 * choice, not an error), negative or non-numeric is an error. Mirrors R14's
 * `parseMaxLoadOnTop` (own blank/0/negative handling, distinct from the generic `parseLength`'s
 * positivity-only domain, which would reject a valid `0`) but for a length rather than a
 * weight, so it duplicates its own small mm/in conversion constant rather than widening
 * `parseLength`'s contract (same precedent as `mixedText.ts`'s own header note).
 */
function parseMaxCogOffset(text: string, u: UnitSystem): number | null | 'invalid' {
  const trimmed = text.trim()
  if (trimmed === '') return null
  if (!PLAIN_NUMBER_RE.test(trimmed)) return 'invalid'
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value < 0) return 'invalid'
  return canonicalMm(u === 'imperial' ? value * MM_PER_IN : value)
}

function formatOptionalInputLength(mm: number | null, u: UnitSystem): string {
  return mm === null ? '' : formatInputLength(mm, u)
}

/**
 * B8/criterion 6: a nullable-length field variant of `useMixedNumberField` — blank is a valid
 * terminal state (`onValid(null)`, no error), not an in-progress invalid one. Same resync-on-
 * canonical-change/reformat-on-blur shape, parameterised over `parseMaxCogOffset` rather than
 * `useMixedNumberField`'s required-positive `parse` signature.
 */
function useMixedOptionalLengthField(opts: { path: string; canonical: number | null; unitSystem: UnitSystem; onValid: (v: number | null) => void }) {
  const { path, canonical, unitSystem, onValid } = opts
  const fieldErrors = useMixedStore((s) => s.fieldErrors)
  const setFieldError = useMixedStore((s) => s.setFieldError)
  const [text, setText] = useState(() => formatOptionalInputLength(canonical, unitSystem))
  const lastCanonicalRef = useRef(canonical)
  const lastUnitRef = useRef(unitSystem)

  useEffect(() => {
    if (canonical !== lastCanonicalRef.current || unitSystem !== lastUnitRef.current) {
      setText(formatOptionalInputLength(canonical, unitSystem))
      lastCanonicalRef.current = canonical
      lastUnitRef.current = unitSystem
      setFieldError(path, null)
    }
  }, [canonical, unitSystem, path, setFieldError])

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const v = parseMaxCogOffset(raw, unitSystem)
    if (v === 'invalid') {
      setFieldError(path, MAX_COG_OFFSET_ERROR)
      return
    }
    setFieldError(path, null)
    lastCanonicalRef.current = v
    onValid(v)
  }

  function onBlur() {
    const v = parseMaxCogOffset(text, unitSystem)
    if (v !== 'invalid') setText(formatOptionalInputLength(v, unitSystem))
  }

  return { text, onChange, onBlur, error: fieldErrors[path] }
}

/** Shared shape both `useMixedNumberField` and `useMixedOptionalLengthField` return —
 * `NumField` only needs the rendering contract, not which hook produced it. */
type MixedFieldState = { text: string; onChange: (e: ChangeEvent<HTMLInputElement>) => void; onBlur: () => void; error: string | undefined }

function NumField({
  id,
  label,
  disabled,
  field,
}: {
  id: string
  label: string
  disabled: boolean
  field: MixedFieldState
}) {
  const errorId = `${id}-error`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        value={field.text}
        disabled={disabled}
        aria-invalid={field.error ? true : undefined}
        aria-describedby={field.error ? errorId : undefined}
        onChange={field.onChange}
        onBlur={field.onBlur}
      />
      {field.error && (
        <p id={errorId} role="alert">
          {field.error}
        </p>
      )}
    </div>
  )
}

/**
 * Mixed-pallet pallet/limits panel (task W6, spec §8 "Pallet and limits: the existing pallet
 * picker; max load height, max gross; min support under Advanced"). Not a reuse of the shared
 * `PalletPicker` (its `pallet`/`onChange` props bind dimension-field *errors* through
 * `useNumberField`'s hardwired `'app'|'case'` store union — widening that for a third tool
 * isn't this task's brief) — a small self-contained equivalent against `mixedStore`'s own
 * `pallet`/`constraints`/`fieldErrors`, same preset-or-custom pattern.
 */
function MixedPalletLimitsPanel() {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const pallet = useMixedStore((s) => s.pallet)
  const setPallet = useMixedStore((s) => s.setPallet)
  const constraints = useMixedStore((s) => s.constraints)
  const setConstraints = useMixedStore((s) => s.setConstraints)
  const readOnly = useMixedStore((s) => s.readOnly)
  const [advancedOpen, setAdvancedOpen] = useState(false)

  const matchedPreset = FALLBACK_PALLETS.find(
    (p) => p.name === pallet.name && p.length_mm === pallet.length_mm && p.width_mm === pallet.width_mm && p.height_mm === pallet.height_mm && p.weight_kg === pallet.weight_kg,
  )
  const selectValue = matchedPreset ? matchedPreset.name : '__custom__'

  function selectPreset(e: ChangeEvent<HTMLSelectElement>) {
    const found = FALLBACK_PALLETS.find((p) => p.name === e.target.value)
    if (!found) return
    setPallet({ name: found.name, length_mm: found.length_mm, width_mm: found.width_mm, height_mm: found.height_mm, weight_kg: found.weight_kg })
  }

  const length = useMixedNumberField({
    path: 'pallet.length_mm',
    canonical: pallet.length_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    onValid: (v) => setPallet({ ...pallet, length_mm: v, name: 'Custom' }),
  })
  const width = useMixedNumberField({
    path: 'pallet.width_mm',
    canonical: pallet.width_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    onValid: (v) => setPallet({ ...pallet, width_mm: v, name: 'Custom' }),
  })
  const height = useMixedNumberField({
    path: 'pallet.height_mm',
    canonical: pallet.height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    onValid: (v) => setPallet({ ...pallet, height_mm: v, name: 'Custom' }),
  })
  const weight = useMixedNumberField({
    path: 'pallet.weight_kg',
    canonical: pallet.weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    onValid: (v) => setPallet({ ...pallet, weight_kg: v, name: 'Custom' }),
  })
  const maxHeight = useMixedNumberField({
    path: 'constraints.max_load_height_mm',
    canonical: constraints.max_load_height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    onValid: (v) => setConstraints({ ...constraints, max_load_height_mm: v }),
  })
  const maxWeight = useMixedNumberField({
    path: 'constraints.max_gross_weight_kg',
    canonical: constraints.max_gross_weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    onValid: (v) => setConstraints({ ...constraints, max_gross_weight_kg: v }),
  })
  const maxCogOffset = useMixedOptionalLengthField({
    path: 'constraints.max_cog_offset_mm',
    canonical: constraints.max_cog_offset_mm,
    unitSystem,
    onValid: (v) => setConstraints({ ...constraints, max_cog_offset_mm: v }),
  })

  function handleMinSupportChange(e: ChangeEvent<HTMLInputElement>) {
    const pct = Number(e.target.value)
    if (!Number.isFinite(pct)) return
    const clamped = Math.min(100, Math.max(50, pct))
    setConstraints({ ...constraints, min_support_frac: Math.round(clamped) / 100 })
  }

  return (
    <div className="mixed-pallet-limits-panel">
      <fieldset data-testid="mixed-pallet-section">
        <legend>Pallet</legend>
        <div className="field">
          <label htmlFor="mixed-pallet-select">Pallet</label>
          <select id="mixed-pallet-select" value={selectValue} disabled={readOnly} onChange={selectPreset}>
            {selectValue === '__custom__' && <option value="__custom__">{pallet.name}</option>}
            {FALLBACK_PALLETS.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
        <NumField id="mixed-pallet-length" label="Pallet length" disabled={readOnly} field={length} />
        <NumField id="mixed-pallet-width" label="Pallet width" disabled={readOnly} field={width} />
        <NumField id="mixed-pallet-height" label="Pallet height" disabled={readOnly} field={height} />
        <NumField id="mixed-pallet-weight" label="Pallet weight" disabled={readOnly} field={weight} />
      </fieldset>
      <fieldset data-testid="mixed-limits-section">
        <legend>Limits</legend>
        <NumField id="mixed-limit-max-height" label="Max load height" disabled={readOnly} field={maxHeight} />
        <NumField id="mixed-limit-max-weight" label="Max gross weight" disabled={readOnly} field={maxWeight} />
        {/* B8/criterion 6 (task W13): blank = no limit (the default); 0 and any positive
            number up to 5,000 mm/5m are accepted (B2 ge=0/le=5000); negative shows an inline
            error. Lives in the main Limits section, not Advanced — it's a user-facing load
            quality control, like Max load height/Max gross weight above it, not a solver
            tuning knob like min support. */}
        <NumField id="mixed-limit-max-cog-offset" label="Max off-centre" disabled={readOnly} field={maxCogOffset} />
        <details open={advancedOpen} onToggle={(e) => setAdvancedOpen(e.currentTarget.open)}>
          <summary>Advanced</summary>
          <div className="field">
            <label htmlFor="mixed-limit-min-support">Min support (%)</label>
            <input
              id="mixed-limit-min-support"
              type="number"
              min={50}
              max={100}
              step={1}
              disabled={readOnly}
              value={Math.round(constraints.min_support_frac * 100)}
              onChange={handleMinSupportChange}
            />
          </div>
        </details>
      </fieldset>
    </div>
  )
}

/**
 * Mixed-pallet tool (task W6, spec §8): grid + pallet/limits + results (summary, build
 * table) + viewer + legend + build list, driven by the one `useMixedPallet()` call — the
 * third `AppBody` arm, same shape as `CaseAppBody`/`PalletAppBody` (own query hook, own
 * input/viewer/table trio). `App.tsx` owns the header (`ModeSwitch`/`TopBar`); this is only
 * the body.
 *
 * R19 fix round 1 (W6-F1): `OrderGrid` now reads `mixedStore.readOnly` itself (same
 * direct-store-read convention as `PalletPicker.tsx`) and disables every cell plus the
 * Add/Paste/Import/per-row Duplicate/Delete actions.
 *
 * R20 fix (W7): a withheld `onPasteRows` callback alone left the empty-state Paste/Template
 * buttons inert but still visible in a read-only shared view. `MixedSummary` now takes its
 * own `readOnly` prop and omits both buttons entirely when set, so this component passes
 * `mixedStore.readOnly` straight through rather than only gating the callback.
 */
export function MixedTool() {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const rows = useMixedStore((s) => s.rows)
  const readOnly = useMixedStore((s) => s.readOnly)
  const pallet = useMixedStore((s) => s.pallet)
  const constraints = useMixedStore((s) => s.constraints)
  const selectedBuildId = useMixedStore((s) => s.selectedBuildId)
  const setSelectedBuildId = useMixedStore((s) => s.setSelectedBuildId)
  const visibleLayers = useMixedStore((s) => s.visibleLayers)
  const setVisibleLayers = useMixedStore((s) => s.setVisibleLayers)
  const topView = useMixedStore((s) => s.topView)
  const setTopView = useMixedStore((s) => s.setTopView)
  const toInputs = useMixedStore((s) => s.toInputs)
  // R23 (criterion 8 fallback): `project`/`shared` identity drives the "build once on open"
  // auto-arm effect below; `armBuild` wires the "Build pallets" button.
  const project = useMixedStore((s) => s.project)
  const shared = useMixedStore((s) => s.shared)
  const armBuild = useMixedStore((s) => s.armBuild)

  const { data, error, isCurrent, isLongRunning, totalCases, isLargeOrder } = useMixedPallet(true)

  const [highlightedSku, setHighlightedSku] = useState<string | null>(null)
  const [exportError, setExportError] = useState<string | null>(null)
  const [importOpen, setImportOpen] = useState(false)

  // R23 "build once on open": a shared view or loaded project above the threshold arms one
  // auto-build without needing a button press. `project ?? shared` changing identity (a new
  // object from `loadFromShare`/`loadProject`, or already set before this component's first
  // render — e.g. navigating straight to a share URL) is the "an open just happened" signal;
  // `loadIdentityRef`'s sentinel initial value guarantees the very first render counts as a
  // transition too, so a direct share/project-URL load (already in the store before mount)
  // is covered, not just an in-app "Open" while already in Mixed mode.
  const loadIdentityRef = useRef<unknown>(LOAD_IDENTITY_SENTINEL)
  // W10 (controller ruling R32): a freshly loaded share link's `view.visible_layers` (spec
  // §7) must survive exactly the first build/result that arrives for it. Latched here (not
  // as a `mixedStore` field) because it's one-shot UI behaviour, not persisted state — set
  // only when the load transition is a *share* load (`loadIdentity === shared`, `shared` not
  // `project`), since only a share payload carries a real saved `visible_layers` worth
  // protecting; a loaded project's `visibleLayers: 1` (`mixedStore.loadProject`) is just the
  // same throwaway default a fresh session already starts with — granting it the same grace
  // would resurrect this very bug the first time a multi-layer-build project is opened.
  // Consumed by the layer-reset effect below the moment a build actually appears.
  const visibleLayersGraceRef = useRef(false)
  useEffect(() => {
    const loadIdentity = project ?? shared
    if (loadIdentity !== loadIdentityRef.current) {
      loadIdentityRef.current = loadIdentity
      if (loadIdentity !== null) {
        if (loadIdentity === shared) visibleLayersGraceRef.current = true
        if (isLargeOrder) armBuild()
      }
    }
  }, [project, shared, isLargeOrder, armBuild])

  // Keeps the selected build valid as results change (mirrors the auto-select-top-solution
  // convention in `TopBar.tsx`'s shared-notice effect): once a build no longer exists in the
  // latest result (or none was ever selected), fall back to the first build.
  useEffect(() => {
    if (!data || data.builds.length === 0) return
    if (!data.builds.some((b) => b.build_id === selectedBuildId)) {
      setSelectedBuildId(data.builds[0]!.build_id)
    }
  }, [data, selectedBuildId, setSelectedBuildId])

  const build = data?.builds.find((b) => b.build_id === selectedBuildId)

  // W10 (controller ruling R32): the layer slider defaults to ALL of the selected build's
  // layers, mirroring `Viewer3D`'s own `solution?.layers ?? 1` /
  // `useEffect([solution?.solution_key, solution?.layers])` reset-on-new-solution convention
  // — whenever a result arrives for a new request, or the selected build changes, `build`'s
  // identity changes too (a new `data` object, or the same `data` with a different
  // `selectedBuildId`), which both re-triggers this effect and clamps to the new build's own
  // count by construction. The one exception is the grace above: a share link's saved
  // `visible_layers` survives exactly the first build that appears for it.
  useEffect(() => {
    if (!build) return
    if (visibleLayersGraceRef.current) {
      visibleLayersGraceRef.current = false
      return
    }
    setVisibleLayers(Math.max(build.layers.length, 1))
  }, [build, setVisibleLayers])

  // The viewer/legend/build-list need the order's full SKU shape (dims etc.), not the grid's
  // raw/parsed cell pairs — reuses `toInputs()` the same way `useMixedPallet` does; mid-edit
  // invalidity (a transient parse error) just means an empty SKU list until the edit settles.
  const candidate = toInputs()
  const skus = 'errors' in candidate ? [] : candidate.skus

  // R27.2 (controller finding): the displayed result is "stale" only in the specific sense
  // this ruling names — a *large* order (R23's own Build-pallets gate) that already has a
  // previous result on screen but whose request no longer matches the current inputs (not
  // yet built since an edit, or edited again since the last build). A below-threshold
  // order's brief, auto-recovering `isCurrent=false` during its own debounce window is
  // deliberately excluded (see this file's test suite's own scope note) — only the R23
  // large-order path ever shows a stale notice or dims anything.
  const isStale = isLargeOrder && data !== undefined && !isCurrent

  function handleDownloadTemplate() {
    const blob = new Blob([templateCsv(unitSystem)], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    triggerDownload(url, 'mixed-pallet-order-template.csv')
    URL.revokeObjectURL(url)
  }

  async function handlePdfBuild(buildId: string) {
    if (!isCurrent) return
    if ('errors' in candidate) return
    setExportError(null)
    try {
      const blob = await postMixedReport(candidate, unitSystem, [buildId])
      const url = URL.createObjectURL(blob)
      triggerDownload(url, `mixed-pallet-${buildId}.pdf`)
      URL.revokeObjectURL(url)
    } catch (e) {
      setExportError(e instanceof Error ? e.message : 'PDF export failed')
    }
  }

  const topOnlySkuIds = rows.filter((r) => r.top_only).map((r) => r.sku_id)

  return (
    <>
      <aside className="app-left-panel mixed-left-panel">
        <MixedPalletLimitsPanel />
      </aside>
      <main className="app-centre mixed-centre">
        <OrderGrid />
        <MixedNotices error={error} />
        {/* R29.1 (controller finding from the W9 after2 shots): this banner is the one action
            a large-order user needs to take next, so it must never be dimmed along with
            results that are themselves stale — rendered as a sibling BEFORE the `is-stale`-
            eligible wrap below, never inside it (that's why it moved out of `MixedSummary`
            into its own `MixedBuildBanner`, which only `MixedTool` can place this way). */}
        <MixedBuildBanner totalCases={totalCases} onBuildPallets={armBuild} />
        {/* R27.2 fix round 1 (SwiftShader/headless WebGL-context-loss finding, see report):
            always mounted (same "live region present, conditionally empty" convention as
            `OrderGrid`'s own row-error line and `solve-live-region`) rather than conditionally
            mounted/unmounted — a stale<->current transition must never itself add/remove a box
            from the layout above the 3D viewer, or the resulting canvas resize can lose the
            WebGL context on resource-constrained software rendering (confirmed via a debug
            repro: the exact same large build rendered fine with no edit, but lost its context
            the instant this paragraph's mount/unmount shifted the viewer's available height). */}
        <p role="status" data-testid="mixed-stale-notice">
          {isStale ? STALE_RESULTS_MESSAGE : ''}
        </p>
        <div className={isStale ? 'mixed-summary-wrap is-stale' : 'mixed-summary-wrap'} aria-busy={isStale ? false : undefined}>
          <MixedSummary
            summary={data?.summary}
            skuCount={rows.length}
            topOnlySkuIds={topOnlySkuIds}
            unitSystem={unitSystem}
            readOnly={readOnly}
            onPasteRows={readOnly ? undefined : () => setImportOpen(true)}
            onDownloadTemplate={handleDownloadTemplate}
          />
        </div>
        <LongSearchNotice show={isLongRunning} />
        {exportError && <p role="alert">{exportError}</p>}
        {data && <UnplaceableBanner unplaceable={data.unplaceable} skus={skus} pallet={pallet} constraints={constraints} unitSystem={unitSystem} />}
        <div className={isStale ? 'mixed-viewer-wrap is-stale' : 'mixed-viewer-wrap'} aria-busy={isStale ? false : undefined}>
          <MixedViewer3D
            build={build}
            skus={skus}
            pallet={pallet}
            visibleLayers={visibleLayers}
            onVisibleLayersChange={(n) => {
              setVisibleLayers(n)
              setTopView(false)
            }}
            topView={topView}
            highlightedSku={highlightedSku}
          />
          <MixedLegend build={build} skus={skus} highlightedSku={highlightedSku} onHighlightChange={setHighlightedSku} />
        </div>
      </main>
      <footer className="app-bottom mixed-bottom">
        <div className={isStale ? 'mixed-buildresults-wrap is-stale' : 'mixed-buildresults-wrap'} aria-busy={isStale ? false : undefined}>
          {data && <BuildTable builds={data.builds} selectedBuildId={selectedBuildId} onSelectBuild={setSelectedBuildId} onPdfBuild={handlePdfBuild} unitSystem={unitSystem} isCurrent={isCurrent} />}
          <BuildList build={build} skus={skus} unitSystem={unitSystem} />
        </div>
        {data && data.builds.length > 0 && (
          <FreightPanel
            tool="mixed"
            handlingUnits={data.builds.map((b) => mixedBuildHandlingUnit(b, pallet))}
            parcelPackages={mixedParcelPackages(skus)}
            totalUnits={skus.reduce((sum, s) => sum + s.qty, 0)}
          />
        )}
      </footer>
      {importOpen && <OrderImportDialog onClose={() => setImportOpen(false)} />}
    </>
  )
}
