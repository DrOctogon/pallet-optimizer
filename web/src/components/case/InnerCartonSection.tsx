import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { PAPERBOARDS, INNER_STYLES, newInnerSpec } from '../../lib/paperboardDefaults.ts'
import type { InnerSpec } from '../../lib/caseSchemaV3.ts'
import { parseCounts } from '../../lib/countParser.ts'
import { formatInputLength, gsmToLbPerMsf, inToMm, lbPerMsfToGsm, mmToIn3dp, mmToPt, parseLength, ptToMm } from '../../lib/units.ts'
import type { UnitSystem, Upright } from '../../lib/schema.ts'
import { useNumberField } from '../../lib/useNumberField.ts'
import { Disclosure, NumField, UprightCheckboxes } from './CaseInputPanel.tsx'

function trimZeros(s: string): string {
  if (!s.includes('.')) return s
  return s.replace(/0+$/, '').replace(/\.$/, '')
}

/** Caliper display (§9 "Units": imperial shows caliper in pt). `mmToPt(0.457)` is
 * 17.99…, which at 1 dp rounds to 18.0 — strips to "18" (sbs-18's nominal caliper). */
function formatInnerCaliper(mm: number, u: UnitSystem): string {
  if (u === 'imperial') return trimZeros((Math.round(mmToPt(mm) * 10) / 10).toFixed(1))
  return trimZeros(String(Math.round(mm * 100) / 100))
}

function parseInnerCaliper(text: string, u: UnitSystem): number | 'invalid' {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return 'invalid'
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v <= 0) return 'invalid'
  const mm = u === 'imperial' ? ptToMm(v) : v
  return Math.round(mm * 10000) / 10000
}

function formatInnerGrammage(gsm: number, u: UnitSystem): string {
  return u === 'imperial' ? trimZeros(String(Math.round(gsmToLbPerMsf(gsm) * 100) / 100)) : trimZeros(String(Math.round(gsm * 10) / 10))
}

function parseInnerGrammage(text: string, u: UnitSystem): number | 'invalid' {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return 'invalid'
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v <= 0) return 'invalid'
  return u === 'imperial' ? lbPerMsfToGsm(v) : v
}

/** Small (0–100 mm) length field — clearance, glue, tuck. Unlike `parseLength`, 0 is a
 * valid value here (no clearance / no flap), so it can't reuse that >0 validator. */
function formatSmallLength(mm: number, u: UnitSystem): string {
  return u === 'imperial' ? mmToIn3dp(mm).toFixed(3) : trimZeros(String(Math.round(mm * 10000) / 10000))
}

function parseSmallLength(text: string, u: UnitSystem): number | 'invalid' {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return 'invalid'
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v < 0) return 'invalid'
  const mm = u === 'imperial' ? inToMm(v) : v
  if (mm > 100) return 'invalid'
  return Math.round(mm * 10000) / 10000
}

function parseUnitsInt(text: string): number | 'invalid' {
  const trimmed = text.trim()
  if (!/^\d+$/.test(trimmed)) return 'invalid'
  const n = Number(trimmed)
  if (n < 1 || n > 200) return 'invalid'
  return n
}

/** A decorative per-style diagram placeholder (no real artwork exists yet; `alt=""` is
 * what the spec and accessibility tests actually require). */
const DIAGRAM_SRC = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="36"><rect width="46" height="34" x="1" y="1" fill="none" stroke="currentColor"/></svg>')

// --- Fixed / Designed sizing tabs -------------------------------------------

function InnerFixedTab({ inner, patch, unitSystem }: { inner: InnerSpec; patch: (p: Partial<InnerSpec>) => void; unitSystem: UnitSystem }) {
  const sizingRaw = inner.sizing
  // Hooks must run unconditionally every render (rules-of-hooks); this tab is only ever
  // mounted once `inner.sizing.kind` is already 'fixed' (set by the same click handler
  // that switches the tab), so the fallback dims/units below are never actually shown.
  const isFixed = sizingRaw.kind === 'fixed'
  const dims = isFixed ? sizingRaw.dims_mm : { length: 100, width: 100, height: 100 }
  const basis = isFixed ? sizingRaw.basis : 'inside'
  const units = isFixed ? sizingRaw.units : 1

  function setBasis(next: 'inside' | 'outside') {
    patch({ sizing: { kind: 'fixed', basis: next, dims_mm: dims, units } })
  }

  const length = useNumberField({
    id: 'inner-fixed-length',
    store: 'case',
    canonical: dims.length,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patch({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, length: v }, units } }),
  })
  const width = useNumberField({
    id: 'inner-fixed-width',
    store: 'case',
    canonical: dims.width,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patch({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, width: v }, units } }),
  })
  const height = useNumberField({
    id: 'inner-fixed-height',
    store: 'case',
    canonical: dims.height,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patch({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, height: v }, units } }),
  })
  const unitsField = useNumberField({
    id: 'inner-fixed-units',
    store: 'case',
    canonical: units,
    unitSystem,
    format: (v) => String(v),
    parse: (text) => parseUnitsInt(text),
    errorMessage: 'Enter a whole number from 1 to 200',
    onValid: (v) => v !== null && patch({ sizing: { kind: 'fixed', basis, dims_mm: dims, units: v } }),
  })

  if (!isFixed) return null

  return (
    <div data-testid="inner-sizing-fixed">
      <div className="unit-toggle" role="group" aria-label="Inner basis">
        <button type="button" aria-pressed={basis === 'inside'} onClick={() => setBasis('inside')}>
          Inside
        </button>
        <button type="button" aria-pressed={basis === 'outside'} onClick={() => setBasis('outside')}>
          Outside
        </button>
      </div>
      <NumField id="inner-fixed-length" label="Length" controller={length} />
      <NumField id="inner-fixed-width" label="Width" controller={width} />
      <NumField id="inner-fixed-height" label="Height" controller={height} />
      <NumField id="inner-fixed-units" label="Units" controller={unitsField} />
    </div>
  )
}

/** Mirrors `CaseInputPanel.tsx`'s `SearchSizingTab` (same Phase 2 count-parser pattern),
 * but writes to `inner.sizing.units_per_inner` instead of the case's `sizing.counts`. */
function InnerDesignedTab({ inner, patch }: { inner: InnerSpec; patch: (p: Partial<InnerSpec>) => void }) {
  const sizingRaw = inner.sizing
  const isDesigned = sizingRaw.kind === 'designed'
  const initialCounts = isDesigned ? sizingRaw.units_per_inner : [6]
  const [text, setText] = useState(() => initialCounts.join(', '))
  const [localError, setLocalError] = useState<string | null>(null)
  const lastCountsRef = useRef<number[] | null>(isDesigned ? sizingRaw.units_per_inner : null)
  // §9.1: the Designed-inner-over-the-cap 422 message, shown inline under this field, linked
  // by its own aria-describedby id (CaseNotices no longer duplicates this as a centre banner).
  const capError = useCaseStore((s) => s.fieldErrors['inner.sizing'])

  useEffect(() => {
    if (sizingRaw.kind !== 'designed') return
    if (sizingRaw.units_per_inner === lastCountsRef.current) return
    lastCountsRef.current = sizingRaw.units_per_inner
    setText(sizingRaw.units_per_inner.join(', '))
    setLocalError(null)
  }, [sizingRaw])

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const result = parseCounts(raw)
    if (!result.ok) {
      setLocalError(result.message)
      return
    }
    setLocalError(null)
    lastCountsRef.current = result.counts
    patch({ sizing: { kind: 'designed', units_per_inner: result.counts } })
  }

  if (!isDesigned) return null

  const errorId = 'inner-units-per-inner-error'
  const capErrorId = 'inner-units-per-inner-cap-error'
  const describedBy = [localError ? errorId : null, capError ? capErrorId : null].filter(Boolean).join(' ') || undefined
  return (
    <div className="field" data-testid="inner-sizing-designed">
      <label htmlFor="inner-units-per-inner">Units per inner</label>
      <input
        id="inner-units-per-inner"
        type="text"
        value={text}
        aria-invalid={localError ? true : undefined}
        aria-describedby={describedBy}
        onChange={handleChange}
      />
      {localError && (
        <p id={errorId} role="alert">
          {localError}
        </p>
      )}
      {capError && (
        <p id={capErrorId} role="alert">
          {capError}
        </p>
      )}
    </div>
  )
}

// --- Everything shown once the inner is switched on -------------------------

function InnerCartonFields({ inner, setInner, unitSystem }: { inner: InnerSpec; setInner: (i: InnerSpec | null) => void; unitSystem: UnitSystem }) {
  const caseSizingKind = useCaseStore((s) => s.inputs.sizing.kind)
  const patchCaseInputs = useCaseStore((s) => s.patchInputs)

  function patch(p: Partial<InnerSpec>) {
    setInner({ ...inner, ...p })
  }

  function selectSizingTab(kind: 'fixed' | 'designed') {
    if (kind === inner.sizing.kind) return
    if (kind === 'fixed') {
      patch({ sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 100, width: 100, height: 100 }, units: 6 } })
      return
    }
    patch({ sizing: { kind: 'designed', units_per_inner: [6] } })
    // §4.1: a Designed inner requires case sizing.kind === "search" (caseSchemaV3.ts's
    // superRefine) — keep the request valid instead of letting it 422 on submit.
    if (caseSizingKind !== 'search') patchCaseInputs({ sizing: { kind: 'search', counts: [12] } })
  }

  function selectBoard(e: ChangeEvent<HTMLSelectElement>) {
    const board = PAPERBOARDS.find((b) => b.key === e.target.value)
    if (board) patch({ board })
  }

  function selectStyle(style: InnerSpec['style']) {
    patch({ style })
  }

  function toggleUpright(value: Upright) {
    const current = inner.allowed_upright
    if (current.includes(value)) {
      if (current.length <= 1) return
      patch({ allowed_upright: current.filter((u) => u !== value) })
      return
    }
    patch({ allowed_upright: [...current, value] })
  }

  const caliper = useNumberField({
    id: 'inner-board-caliper',
    store: 'case',
    canonical: inner.board.caliper_mm,
    unitSystem,
    format: formatInnerCaliper,
    parse: parseInnerCaliper,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patch({ board: { ...inner.board, caliper_mm: v } }),
  })
  const grammage = useNumberField({
    id: 'inner-board-grammage',
    store: 'case',
    canonical: inner.board.grammage_gsm,
    unitSystem,
    format: formatInnerGrammage,
    parse: parseInnerGrammage,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patch({ board: { ...inner.board, grammage_gsm: v } }),
  })
  const clearanceLength = useNumberField({
    id: 'inner-clearance-length',
    store: 'case',
    canonical: inner.clearance_mm.length,
    unitSystem,
    format: formatSmallLength,
    parse: parseSmallLength,
    errorMessage: 'Enter a number from 0 to 100 mm',
    onValid: (v) => v !== null && patch({ clearance_mm: { ...inner.clearance_mm, length: v } }),
  })
  const clearanceWidth = useNumberField({
    id: 'inner-clearance-width',
    store: 'case',
    canonical: inner.clearance_mm.width,
    unitSystem,
    format: formatSmallLength,
    parse: parseSmallLength,
    errorMessage: 'Enter a number from 0 to 100 mm',
    onValid: (v) => v !== null && patch({ clearance_mm: { ...inner.clearance_mm, width: v } }),
  })
  const clearanceHeight = useNumberField({
    id: 'inner-clearance-height',
    store: 'case',
    canonical: inner.clearance_mm.height,
    unitSystem,
    format: formatSmallLength,
    parse: parseSmallLength,
    errorMessage: 'Enter a number from 0 to 100 mm',
    onValid: (v) => v !== null && patch({ clearance_mm: { ...inner.clearance_mm, height: v } }),
  })
  const glue = useNumberField({
    id: 'inner-blank-glue',
    store: 'case',
    canonical: inner.blank.glue_mm,
    unitSystem,
    format: formatSmallLength,
    parse: parseSmallLength,
    errorMessage: 'Enter a number from 0 to 100 mm',
    onValid: (v) => v !== null && patch({ blank: { ...inner.blank, glue_mm: v } }),
  })
  const tuck = useNumberField({
    id: 'inner-blank-tuck',
    store: 'case',
    canonical: inner.blank.tuck_mm,
    unitSystem,
    format: formatSmallLength,
    parse: parseSmallLength,
    errorMessage: 'Enter a number from 0 to 100 mm',
    onValid: (v) => v !== null && patch({ blank: { ...inner.blank, tuck_mm: v } }),
  })

  return (
    <>
      <div role="tablist" aria-label="Inner sizing mode">
        <button type="button" role="tab" aria-selected={inner.sizing.kind === 'fixed'} onClick={() => selectSizingTab('fixed')}>
          Fixed inner
        </button>
        <button type="button" role="tab" aria-selected={inner.sizing.kind === 'designed'} onClick={() => selectSizingTab('designed')}>
          Designed inner
        </button>
      </div>
      {inner.sizing.kind === 'fixed' && <InnerFixedTab inner={inner} patch={patch} unitSystem={unitSystem} />}
      {inner.sizing.kind === 'designed' && <InnerDesignedTab inner={inner} patch={patch} />}

      <div className="field">
        <label htmlFor="inner-board-select">Board</label>
        <select id="inner-board-select" value={inner.board.key} onChange={selectBoard}>
          {PAPERBOARDS.map((b) => (
            <option key={b.key} value={b.key}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      {inner.board.derived && <p id="inner-board-derived-note">derived — check with your mill</p>}
      <NumField id="inner-board-caliper" label="Caliper" controller={caliper} />
      <NumField id="inner-board-grammage" label="Grammage (basis weight)" controller={grammage} />

      <fieldset>
        <legend>Closing style</legend>
        <div role="radiogroup" aria-label="Closing style">
          {INNER_STYLES.map((opt) => (
            <label key={opt.key} className="inner-style-option">
              <input type="radio" name="inner-style" checked={inner.style === opt.key} onChange={() => selectStyle(opt.key)} />
              <img src={DIAGRAM_SRC} alt="" />
              <span className="inner-style-label">{opt.label}</span>
              <span className="inner-style-description">{opt.description}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <NumField id="inner-clearance-length" label="Clearance (length)" controller={clearanceLength} />
      <NumField id="inner-clearance-width" label="Clearance (width)" controller={clearanceWidth} />
      <NumField id="inner-clearance-height" label="Clearance (height)" controller={clearanceHeight} />

      <Disclosure id="inner-advanced-fields" title="Advanced">
        <NumField id="inner-blank-glue" label="Glue flap" controller={glue} />
        <NumField id="inner-blank-tuck" label="Tuck flap" controller={tuck} />
        <UprightCheckboxes idPrefix="inner-upright" value={inner.allowed_upright} onToggle={toggleUpright} />
      </Disclosure>
    </>
  )
}

// --- Top level ----------------------------------------------------------------

/**
 * Inner carton section (task W3, §9): sits between Product and Case in
 * `CaseInputPanel.tsx`, collapsed by default behind a "Use an inner carton" switch.
 * Reads `unitSystem` and `inputs.inner` straight from the stores (no props), matching
 * the brief's `<InnerCartonSection />` interface.
 */
export function InnerCartonSection() {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const inner = useCaseStore((s) => s.inputs.inner)
  const setInner = useCaseStore((s) => s.setInner)
  const caseSizingKind = useCaseStore((s) => s.inputs.sizing.kind)
  const patchCaseInputs = useCaseStore((s) => s.patchInputs)

  function toggleOn() {
    if (inner) {
      setInner(null)
      return
    }
    const next = newInnerSpec()
    setInner(next)
    // newInnerSpec() defaults to Designed sizing, which requires case sizing.kind ===
    // "search" (see InnerCartonFields.selectSizingTab's matching guard).
    if (next.sizing.kind === 'designed' && caseSizingKind !== 'search') {
      patchCaseInputs({ sizing: { kind: 'search', counts: [12] } })
    }
  }

  return (
    <fieldset id="case-section-inner" tabIndex={-1} data-testid="case-inner-section">
      <legend>Inner carton</legend>
      <div className="field">
        <label htmlFor="inner-use-switch" className="checkbox-label">
          <input id="inner-use-switch" type="checkbox" role="switch" checked={inner !== null} onChange={toggleOn} />
          Use an inner carton
        </label>
      </div>
      {inner && <InnerCartonFields inner={inner} setInner={setInner} unitSystem={unitSystem} />}
    </fieldset>
  )
}
