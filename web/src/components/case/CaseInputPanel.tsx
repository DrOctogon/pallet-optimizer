import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import type { ApiError } from '../../lib/api.ts'
import { getBoards } from '../../lib/caseApi.ts'
import { BOARDS, CASE_PRESETS, defaultAllowances } from '../../lib/caseDefaults.ts'
import type { CaseStyle } from '../../lib/caseDefaults.ts'
import { useSavedCases } from '../../lib/useSavedCases.ts'
import { parseCounts } from '../../lib/countParser.ts'
import {
  formatInputLength,
  formatInputWeight,
  gsmToLbPerMsf,
  inToMm,
  lbPerMsfToGsm,
  mmToIn3dp,
  parseLength,
  parseOptionalLength,
  parseWeight,
} from '../../lib/units.ts'
import type { UnitSystem, Upright } from '../../lib/schema.ts'
import type { CaseDesignInputs } from '../../lib/caseSchema.ts'
import { useNumberField } from '../../lib/useNumberField.ts'
import { PalletPicker } from '../PalletPicker.tsx'
import { CasePresetPicker } from '../CasePresetPicker.tsx'
import type { CasePresetDims } from '../CasePresetPicker.tsx'
import { LevelStepper } from './LevelStepper.tsx'
import { InnerCartonSection } from './InnerCartonSection.tsx'

type LibraryCaseEntry = CaseDesignInputs['library_cases'][number]

/** Generic text-field wrapper around a `useNumberField` controller (mirrors `InputPanel`'s).
 * Exported for `InnerCartonSection.tsx` (task W3), which reuses the same pattern. */
export function NumField({ id, label, controller }: { id: string; label: string; controller: ReturnType<typeof useNumberField> }) {
  const errorId = `${id}-error`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        value={controller.text}
        aria-invalid={controller.error ? true : undefined}
        aria-describedby={controller.error ? errorId : undefined}
        onChange={controller.onChange}
        onBlur={controller.onBlur}
      />
      {controller.error && (
        <p id={errorId} role="alert">
          {controller.error}
        </p>
      )}
    </div>
  )
}

const UPRIGHT_OPTIONS: { value: Upright; label: string }[] = [
  { value: 'H', label: 'Height vertical (this side up)' },
  { value: 'W', label: 'Width vertical' },
  { value: 'L', label: 'Length vertical' },
]

export function UprightCheckboxes({ idPrefix, value, onToggle }: { idPrefix: string; value: Upright[]; onToggle: (u: Upright) => void }) {
  return (
    <>
      {UPRIGHT_OPTIONS.map((o) => (
        <label key={o.value} htmlFor={`${idPrefix}-${o.value}`} className="checkbox-label">
          <input id={`${idPrefix}-${o.value}`} type="checkbox" checked={value.includes(o.value)} onChange={() => onToggle(o.value)} />
          {o.label}
        </label>
      ))}
    </>
  )
}

/** Accessible disclosure (§8: Advanced and Limits sit collapsed by default). Children are
 * not rendered until expanded, so "collapsed" is a real DOM/testing fact, not just CSS.
 * `open`/`onOpenChange` optionally make it controlled (task W7, controller addition): the
 * Limits disclosure is driven by `useCaseStore.limitsOpen` so `CaseNotices`'s "Open Limits"
 * button can expand it from outside this file; omitted, it falls back to local state
 * (Advanced's usage), unchanged from before. Exported for `InnerCartonSection.tsx` (task
 * W3), whose own glue/tuck/uprights fields sit behind the same "Advanced" pattern. */
export function Disclosure({
  id,
  title,
  children,
  open: openProp,
  onOpenChange,
}: {
  id: string
  title: string
  children: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}) {
  const [localOpen, setLocalOpen] = useState(false)
  const controlled = openProp !== undefined
  const open = controlled ? openProp : localOpen
  function toggle() {
    if (controlled) onOpenChange?.(!open)
    else setLocalOpen((o) => !o)
  }
  return (
    <div className="disclosure">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={toggle}>
        {title}
      </button>
      {open && <div id={id}>{children}</div>}
    </div>
  )
}

// --- Product --------------------------------------------------------------

function ProductSection({ unitSystem }: { unitSystem: UnitSystem }) {
  const product = useCaseStore((s) => s.inputs.product)
  const patchInputs = useCaseStore((s) => s.patchInputs)

  const length = useNumberField({
    id: 'case-product-length',
    store: 'case',
    canonical: product.length_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ product: { ...product, length_mm: v } }),
  })
  const width = useNumberField({
    id: 'case-product-width',
    store: 'case',
    canonical: product.width_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ product: { ...product, width_mm: v } }),
  })
  const height = useNumberField({
    id: 'case-product-height',
    store: 'case',
    canonical: product.height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ product: { ...product, height_mm: v } }),
  })
  const weight = useNumberField({
    id: 'case-product-weight',
    store: 'case',
    canonical: product.weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ product: { ...product, weight_kg: v } }),
  })

  function toggleUpright(value: Upright) {
    const current = product.allowed_upright
    if (current.includes(value)) {
      if (current.length <= 1) return
      patchInputs({ product: { ...product, allowed_upright: current.filter((u) => u !== value) } })
      return
    }
    patchInputs({ product: { ...product, allowed_upright: [...current, value] } })
  }

  return (
    <fieldset data-testid="case-product-section">
      <legend>Product</legend>
      <div className="field">
        <label htmlFor="case-product-name">Name</label>
        <input
          id="case-product-name"
          type="text"
          value={product.name}
          onChange={(e: ChangeEvent<HTMLInputElement>) => patchInputs({ product: { ...product, name: e.target.value } })}
        />
      </div>
      <NumField id="case-product-length" label="Length" controller={length} />
      <NumField id="case-product-width" label="Width" controller={width} />
      <NumField id="case-product-height" label="Height" controller={height} />
      <NumField id="case-product-weight" label="Weight" controller={weight} />
      <UprightCheckboxes idPrefix="case-product-upright" value={product.allowed_upright} onToggle={toggleUpright} />
    </fieldset>
  )
}

// --- Case spec (style, board, dividers, uprights) + Advanced --------------

const CASE_STYLE_OPTIONS: { value: CaseStyle; label: string }[] = [
  { value: 'rsc', label: 'RSC (regular slotted)' },
  { value: 'fol', label: 'FOL (full overlap)' },
  { value: 'wrap', label: 'Wrap-around' },
]

function formatCaliper(mm: number, u: UnitSystem): string {
  return u === 'imperial' ? mmToIn3dp(mm).toFixed(3) : String(Math.round(mm * 100) / 100)
}

function parseCaliper(text: string, u: UnitSystem): number | null {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return null
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v <= 0) return null
  const mm = u === 'imperial' ? inToMm(v) : v
  return Math.round(mm * 10000) / 10000
}

function formatGrammage(gsm: number, u: UnitSystem): string {
  return u === 'imperial' ? String(Math.round(gsmToLbPerMsf(gsm) * 100) / 100) : String(Math.round(gsm * 10) / 10)
}

function parseGrammage(text: string, u: UnitSystem): number | null {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return null
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v <= 0) return null
  return u === 'imperial' ? lbPerMsfToGsm(v) : v
}

/** Rounding step (§8: 0–25.4 mm, 0 = none), displayed in mm (metric) or inches (imperial),
 * no unit suffix in the text field like `formatCaliper`/`parseCaliper`. */
function formatRounding(mm: number, u: UnitSystem): string {
  return u === 'imperial' ? mmToIn3dp(mm).toFixed(3) : String(Math.round(mm * 10000) / 10000)
}

function parseRounding(text: string, u: UnitSystem): number | null {
  const trimmed = text.trim()
  if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return null
  const v = Number(trimmed)
  if (!Number.isFinite(v) || v < 0) return null
  const mm = u === 'imperial' ? inToMm(v) : v
  if (mm > 25.4) return null
  return Math.round(mm * 10000) / 10000
}

function CaseSpecSection({ unitSystem }: { unitSystem: UnitSystem }) {
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const { data: boards } = useQuery({ queryKey: ['boards'], queryFn: getBoards })
  const boardOptions = boards ?? BOARDS

  const caliper = useNumberField({
    id: 'case-board-caliper',
    store: 'case',
    canonical: caseSpec.board.caliper_mm,
    unitSystem,
    format: formatCaliper,
    parse: parseCaliper,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, board: { ...caseSpec.board, caliper_mm: v } } }),
  })
  const grammage = useNumberField({
    id: 'case-board-grammage',
    store: 'case',
    canonical: caseSpec.board.grammage_gsm,
    unitSystem,
    format: formatGrammage,
    parse: parseGrammage,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, board: { ...caseSpec.board, grammage_gsm: v } } }),
  })
  const dividerThickness = useNumberField({
    id: 'case-divider-thickness',
    store: 'case',
    canonical: caseSpec.dividers.thickness_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, dividers: { ...caseSpec.dividers, thickness_mm: v } } }),
  })
  const dividerGrammage = useNumberField({
    id: 'case-divider-grammage',
    store: 'case',
    canonical: caseSpec.dividers.grammage_gsm,
    unitSystem,
    format: (v) => String(v),
    parse: (text) => {
      const trimmed = text.trim()
      if (trimmed === '' || !/^\d+(\.\d+)?$/.test(trimmed)) return 'invalid'
      const v = Number(trimmed)
      return v > 0 ? v : 'invalid'
    },
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, dividers: { ...caseSpec.dividers, grammage_gsm: v } } }),
  })

  function selectBoard(e: ChangeEvent<HTMLSelectElement>) {
    const board = boardOptions.find((b) => b.key === e.target.value)
    if (!board) return
    patchInputs({ case: { ...caseSpec, board } })
  }

  function selectStyle(e: ChangeEvent<HTMLSelectElement>) {
    const style = e.target.value as CaseStyle
    patchInputs({ case: { ...caseSpec, style } })
  }

  function toggleUpright(value: Upright) {
    const current = caseSpec.allowed_upright
    if (current.includes(value)) {
      if (current.length <= 1) return
      patchInputs({ case: { ...caseSpec, allowed_upright: current.filter((u) => u !== value) } })
      return
    }
    patchInputs({ case: { ...caseSpec, allowed_upright: [...current, value] } })
  }

  return (
    <fieldset data-testid="case-spec-section">
      <legend>Case</legend>
      <div className="field">
        <label htmlFor="case-style-select">Style</label>
        <select id="case-style-select" value={caseSpec.style} onChange={selectStyle}>
          {CASE_STYLE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="case-board-select">Board</label>
        <select id="case-board-select" value={caseSpec.board.key} onChange={selectBoard}>
          {boardOptions.map((b) => (
            <option key={b.key} value={b.key}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      <NumField id="case-board-caliper" label="Caliper" controller={caliper} />
      <NumField id="case-board-grammage" label="Grammage (basis weight)" controller={grammage} />
      <div className="field">
        <label htmlFor="case-dividers-enabled" className="checkbox-label">
          <input
            id="case-dividers-enabled"
            type="checkbox"
            checked={caseSpec.dividers.enabled}
            onChange={() => patchInputs({ case: { ...caseSpec, dividers: { ...caseSpec.dividers, enabled: !caseSpec.dividers.enabled } } })}
          />
          Dividers
        </label>
      </div>
      <NumField id="case-divider-thickness" label="Divider thickness" controller={dividerThickness} />
      <NumField id="case-divider-grammage" label="Divider grammage" controller={dividerGrammage} />
      <UprightCheckboxes idPrefix="case-upright" value={caseSpec.allowed_upright} onToggle={toggleUpright} />
    </fieldset>
  )
}

function parsePlainNumber(min: number, max: number) {
  return (text: string): number | null | 'invalid' => {
    const trimmed = text.trim()
    if (trimmed === '') return null
    if (!/^-?\d+(\.\d+)?$/.test(trimmed)) return 'invalid'
    const n = Number(trimmed)
    if (!Number.isFinite(n) || n < min || n > max) return 'invalid'
    return n
  }
}

function AdvancedSection({ unitSystem }: { unitSystem: UnitSystem }) {
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const allowances = caseSpec.allowances ?? defaultAllowances(caseSpec.style)

  function setAllowance(key: 'length_t' | 'width_t' | 'height_t', value: number) {
    patchInputs({ case: { ...caseSpec, allowances: { ...allowances, [key]: value } } })
  }

  const lengthT = useNumberField({
    id: 'case-allow-length-t',
    store: 'case',
    canonical: allowances.length_t,
    unitSystem,
    format: (v) => String(v),
    parse: (text, _u) => parsePlainNumber(0, 10)(text),
    errorMessage: 'Enter a number from 0 to 10',
    onValid: (v) => v !== null && setAllowance('length_t', v),
  })
  const widthT = useNumberField({
    id: 'case-allow-width-t',
    store: 'case',
    canonical: allowances.width_t,
    unitSystem,
    format: (v) => String(v),
    parse: (text, _u) => parsePlainNumber(0, 10)(text),
    errorMessage: 'Enter a number from 0 to 10',
    onValid: (v) => v !== null && setAllowance('width_t', v),
  })
  const heightT = useNumberField({
    id: 'case-allow-height-t',
    store: 'case',
    canonical: allowances.height_t,
    unitSystem,
    format: (v) => String(v),
    parse: (text, _u) => parsePlainNumber(0, 10)(text),
    errorMessage: 'Enter a number from 0 to 10',
    onValid: (v) => v !== null && setAllowance('height_t', v),
  })
  const joint = useNumberField({
    id: 'case-joint',
    store: 'case',
    canonical: caseSpec.blank.joint_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, blank: { ...caseSpec.blank, joint_mm: v } } }),
  })
  const flapGap = useNumberField({
    id: 'case-flap-gap',
    store: 'case',
    canonical: caseSpec.blank.flap_gap_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, blank: { ...caseSpec.blank, flap_gap_mm: v } } }),
  })
  const rounding = useNumberField({
    id: 'case-rounding',
    store: 'case',
    canonical: caseSpec.rounding_mm,
    unitSystem,
    format: formatRounding,
    parse: parseRounding,
    errorMessage: 'Enter a number from 0 to 25.4 mm (0 = none)',
    onValid: (v) => v !== null && patchInputs({ case: { ...caseSpec, rounding_mm: v } }),
  })

  return (
    <>
      <NumField id="case-allow-length-t" label="Length allowance (× caliper)" controller={lengthT} />
      <NumField id="case-allow-width-t" label="Width allowance (× caliper)" controller={widthT} />
      <NumField id="case-allow-height-t" label="Height allowance (× caliper)" controller={heightT} />
      <NumField id="case-joint" label="Joint" controller={joint} />
      <NumField id="case-flap-gap" label="Flap gap" controller={flapGap} />
      <NumField id="case-rounding" label="Rounding" controller={rounding} />
    </>
  )
}

// --- Sizing tabs ------------------------------------------------------------

type SizingTab = 'search' | 'fixed' | 'library'

function sizingErrorFor(error: ApiError | null | undefined): string | null {
  if (!error || error.status !== 422) return null
  const body = error.body as { detail?: Array<{ loc?: unknown[] }> } | null
  const isSizing =
    body?.detail?.some((d) => {
      if (!Array.isArray(d.loc) || !d.loc.includes('sizing')) return false
      // Exclude the Designed-inner-over-the-cap detail (loc ends ["inner","sizing"]): that
      // case is handled separately via `caseStore.fieldErrors["inner.sizing"]` below, so it
      // isn't shown twice under the same field.
      const loc = d.loc
      const isInnerSizingCap = loc.length >= 2 && loc[loc.length - 1] === 'sizing' && loc[loc.length - 2] === 'inner'
      return !isInnerSizingCap
    }) ?? false
  return isSizing ? error.message : null
}

function SearchSizingTab({ designError }: { designError: ApiError | null | undefined }) {
  const sizing = useCaseStore((s) => s.inputs.sizing)
  const inner = useCaseStore((s) => s.inputs.inner)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const [text, setText] = useState(() => (sizing.kind === 'search' ? sizing.counts.join(', ') : ''))
  const [localError, setLocalError] = useState<string | null>(null)
  const lastCountsRef = useRef<number[] | null>(sizing.kind === 'search' ? sizing.counts : null)
  // §9.1: the Designed-inner-over-the-cap 422 message, shown inline under this field (its
  // "Inners per case" label makes the connection explicit), linked by its own
  // aria-describedby id, alongside whatever generic sizing error `sizingErrorFor` catches.
  // `CaseNotices` no longer duplicates this as a centre banner.
  const capError = useCaseStore((s) => s.fieldErrors['inner.sizing'])

  useEffect(() => {
    if (sizing.kind !== 'search') return
    if (sizing.counts === lastCountsRef.current) return
    lastCountsRef.current = sizing.counts
    setText(sizing.counts.join(', '))
    setLocalError(null)
  }, [sizing])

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
    patchInputs({ sizing: { kind: 'search', counts: result.counts } })
  }

  const apiError = sizingErrorFor(designError)
  const message = localError ?? apiError
  const errorId = 'sizing-counts-error'
  const capErrorId = 'sizing-counts-cap-error'
  const describedBy = [message ? errorId : null, capError ? capErrorId : null].filter(Boolean).join(' ') || undefined
  // §9: "When on, the case Search count field is labelled 'Inners per case'."
  const label = inner ? 'Inners per case' : 'Counts'

  return (
    <div className="field" data-testid="sizing-search">
      <label htmlFor="sizing-counts">{label}</label>
      <input
        id="sizing-counts"
        type="text"
        value={text}
        aria-invalid={message ? true : undefined}
        aria-describedby={describedBy}
        onChange={handleChange}
      />
      {message && (
        <p id={errorId} role="alert">
          {message}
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

function FixedSizingTab({ unitSystem }: { unitSystem: UnitSystem }) {
  const sizingRaw = useCaseStore((s) => s.inputs.sizing)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  // Hooks must run unconditionally every render (rules-of-hooks); this tab is only ever
  // mounted by `SizingSection` once the store's `sizing.kind` is already 'fixed' (set in
  // the same click handler that switches the local tab), so the fallback below is never
  // actually shown — it only keeps the hook calls below unconditional.
  const isFixed = sizingRaw.kind === 'fixed'
  const dims = isFixed ? sizingRaw.dims_mm : { length: 0, width: 0, height: 0 }
  const basis = isFixed ? sizingRaw.basis : 'inside'

  function applyPreset(preset: CasePresetDims) {
    patchInputs({
      sizing: { kind: 'fixed', basis, dims_mm: { length: preset.length_mm, width: preset.width_mm, height: preset.height_mm ?? dims.height } },
    })
  }

  function setBasis(next: 'inside' | 'outside') {
    patchInputs({ sizing: { kind: 'fixed', basis: next, dims_mm: dims } })
  }

  const length = useNumberField({
    id: 'sizing-fixed-length',
    store: 'case',
    canonical: dims.length,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, length: v } } }),
  })
  const width = useNumberField({
    id: 'sizing-fixed-width',
    store: 'case',
    canonical: dims.width,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, width: v } } }),
  })
  const height = useNumberField({
    id: 'sizing-fixed-height',
    store: 'case',
    canonical: dims.height,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ sizing: { kind: 'fixed', basis, dims_mm: { ...dims, height: v } } }),
  })

  if (!isFixed) return null

  return (
    <div data-testid="sizing-fixed">
      <div className="unit-toggle" role="group" aria-label="Basis">
        <button type="button" aria-pressed={basis === 'inside'} onClick={() => setBasis('inside')}>
          Inside
        </button>
        <button type="button" aria-pressed={basis === 'outside'} onClick={() => setBasis('outside')}>
          Outside
        </button>
      </div>
      <CasePresetPicker target={basis} unitSystem={unitSystem} currentDims={{ length_mm: dims.length, width_mm: dims.width, height_mm: dims.height }} onApply={applyPreset} />
      <NumField id="sizing-fixed-length" label="Length" controller={length} />
      <NumField id="sizing-fixed-width" label="Width" controller={width} />
      <NumField id="sizing-fixed-height" label="Height" controller={height} />
    </div>
  )
}

function LibrarySizingTab() {
  const sizingRaw = useCaseStore((s) => s.inputs.sizing)
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const libraryCases = useCaseStore((s) => s.inputs.library_cases)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const { data: savedCases } = useSavedCases()

  if (sizingRaw.kind !== 'library') return null
  const sizing = sizingRaw

  type Entry = { id: string; label: string; resolved: LibraryCaseEntry }

  const savedEntries: Entry[] = (savedCases ?? []).map((c) => ({
    id: c.id,
    label: `${c.name} (${c.basis})`,
    resolved: {
      id: c.id,
      name: c.name,
      basis: c.basis,
      dims_mm: c.dims_mm,
      style: c.style,
      board: c.board,
      allowances: c.allowances,
      blank: c.blank,
      dividers: c.dividers,
      rounding_mm: c.rounding_mm,
    },
  }))

  const presetEntries: Entry[] = CASE_PRESETS.filter((p) => p.height_mm !== null).map((p) => ({
    id: p.key,
    label: `${p.name} (standard)`,
    resolved: {
      id: p.key,
      name: p.name,
      basis: p.basis,
      dims_mm: { length: p.length_mm, width: p.width_mm, height: p.height_mm! },
      style: caseSpec.style,
      board: caseSpec.board,
      allowances: caseSpec.allowances,
      blank: caseSpec.blank,
      dividers: caseSpec.dividers,
      rounding_mm: caseSpec.rounding_mm,
    },
  }))

  const entries = [...savedEntries, ...presetEntries]

  function toggle(entry: Entry) {
    const included = sizing.case_ids.includes(entry.id)
    const nextIds = included ? sizing.case_ids.filter((id) => id !== entry.id) : [...sizing.case_ids, entry.id]
    const nextLibraryCases = included ? libraryCases.filter((c) => c.id !== entry.id) : [...libraryCases, entry.resolved]
    patchInputs({ sizing: { kind: 'library', case_ids: nextIds }, library_cases: nextLibraryCases })
  }

  return (
    <div data-testid="sizing-library">
      {entries.length === 0 && <p>You haven&apos;t saved any cases yet.</p>}
      {entries.map((entry) => (
        <label key={entry.id} htmlFor={`library-case-${entry.id}`} className="checkbox-label">
          <input
            id={`library-case-${entry.id}`}
            type="checkbox"
            checked={sizing.case_ids.includes(entry.id)}
            onChange={() => toggle(entry)}
          />
          {entry.label}
        </label>
      ))}
    </div>
  )
}

/**
 * Sizing tabs (§8): the active tab is derived directly from `inputs.sizing.kind`, not a
 * separate local state (task W7 fix) — `sizingKind` is the single source of truth, so an
 * external patch to `sizing.kind` (e.g. `CaseNotices`'s "Switch to Search"/"Fixed" buttons,
 * wired in `App.tsx`) is reflected immediately instead of leaving the visible tab stale.
 */
function SizingSection({ unitSystem, designError }: { unitSystem: UnitSystem; designError: ApiError | null | undefined }) {
  const sizingKind = useCaseStore((s) => s.inputs.sizing.kind)
  const inner = useCaseStore((s) => s.inputs.inner)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  // §4.1/§9: a Designed inner requires case sizing.kind === "search" (caseSchemaV3.ts's
  // superRefine) — Fixed and My cases are disabled while it's active, with a note.
  const designedInnerActive = inner !== null && inner.sizing.kind === 'designed'
  const disabledNoteId = 'case-sizing-disabled-note'

  function selectTab(next: SizingTab) {
    if (next === sizingKind) return
    if (next !== 'search' && designedInnerActive) return
    if (next === 'search') patchInputs({ sizing: { kind: 'search', counts: [12] } })
    if (next === 'fixed') patchInputs({ sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 100, width: 100, height: 100 } } })
    if (next === 'library') patchInputs({ sizing: { kind: 'library', case_ids: [] } })
  }

  return (
    <fieldset data-testid="case-sizing-section">
      <legend>Sizing</legend>
      <div role="tablist" aria-label="Sizing mode">
        <button type="button" role="tab" aria-selected={sizingKind === 'search'} onClick={() => selectTab('search')}>
          Search
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sizingKind === 'fixed'}
          disabled={designedInnerActive}
          aria-describedby={designedInnerActive ? disabledNoteId : undefined}
          onClick={() => selectTab('fixed')}
        >
          Fixed
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sizingKind === 'library'}
          disabled={designedInnerActive}
          aria-describedby={designedInnerActive ? disabledNoteId : undefined}
          onClick={() => selectTab('library')}
        >
          My cases
        </button>
      </div>
      {designedInnerActive && (
        <p id={disabledNoteId}>Fixed and My cases case sizing are off while the inner carton is Designed; case sizing follows the inner&apos;s search instead.</p>
      )}
      {sizingKind === 'search' && <SearchSizingTab designError={designError} />}
      {sizingKind === 'fixed' && <FixedSizingTab unitSystem={unitSystem} />}
      {sizingKind === 'library' && <LibrarySizingTab />}
    </fieldset>
  )
}

// --- Limits -----------------------------------------------------------------

function CaseLimitsSection({ unitSystem }: { unitSystem: UnitSystem }) {
  const limits = useCaseStore((s) => s.inputs.limits)
  const patchInputs = useCaseStore((s) => s.patchInputs)

  const maxInsideLength = useNumberField({
    id: 'case-limit-max-inside-length',
    store: 'case',
    canonical: limits.max_inside_mm.length,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a positive number, or leave blank for no limit',
    onValid: (v) => patchInputs({ limits: { ...limits, max_inside_mm: { ...limits.max_inside_mm, length: v } } }),
  })
  const maxInsideWidth = useNumberField({
    id: 'case-limit-max-inside-width',
    store: 'case',
    canonical: limits.max_inside_mm.width,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a positive number, or leave blank for no limit',
    onValid: (v) => patchInputs({ limits: { ...limits, max_inside_mm: { ...limits.max_inside_mm, width: v } } }),
  })
  const maxInsideHeight = useNumberField({
    id: 'case-limit-max-inside-height',
    store: 'case',
    canonical: limits.max_inside_mm.height,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a positive number, or leave blank for no limit',
    onValid: (v) => patchInputs({ limits: { ...limits, max_inside_mm: { ...limits.max_inside_mm, height: v } } }),
  })
  const maxCaseGross = useNumberField({
    id: 'case-limit-max-gross',
    store: 'case',
    canonical: limits.max_case_gross_kg,
    unitSystem,
    format: formatInputWeight,
    parse: (text, u) => {
      if (text.trim() === '') return null
      const v = parseWeight(text, u)
      return v
    },
    allowNull: true,
    errorMessage: 'Enter a positive number, or leave blank for no limit',
    onValid: (v) => patchInputs({ limits: { ...limits, max_case_gross_kg: v } }),
  })
  const warnCaseGross = useNumberField({
    id: 'case-limit-warn-gross',
    store: 'case',
    canonical: limits.warn_case_gross_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ limits: { ...limits, warn_case_gross_kg: v } }),
  })
  const maxAspect = useNumberField({
    id: 'case-limit-max-aspect',
    store: 'case',
    canonical: limits.max_aspect_ratio,
    unitSystem,
    format: (v) => String(v),
    parse: (text, _u) => parsePlainNumber(1, 1000)(text),
    allowNull: true,
    errorMessage: 'Enter a number ≥ 1, or leave blank for no limit',
    onValid: (v) => patchInputs({ limits: { ...limits, max_aspect_ratio: v } }),
  })

  return (
    <>
      <NumField id="case-limit-max-inside-length" label="Max inside length" controller={maxInsideLength} />
      <NumField id="case-limit-max-inside-width" label="Max inside width" controller={maxInsideWidth} />
      <NumField id="case-limit-max-inside-height" label="Max inside height" controller={maxInsideHeight} />
      <NumField id="case-limit-max-gross" label="Max case gross weight" controller={maxCaseGross} />
      <NumField id="case-limit-warn-gross" label="Warn at case gross weight" controller={warnCaseGross} />
      <NumField id="case-limit-max-aspect" label="Max aspect ratio" controller={maxAspect} />
    </>
  )
}

// --- Pallet and constraints --------------------------------------------------

function CasePalletConstraintsSection({ unitSystem }: { unitSystem: UnitSystem }) {
  const constraints = useCaseStore((s) => s.inputs.constraints)
  const pallet = useCaseStore((s) => s.inputs.pallet)
  const patchInputs = useCaseStore((s) => s.patchInputs)

  const maxHeight = useNumberField({
    id: 'case-constraint-max-height',
    store: 'case',
    canonical: constraints.max_load_height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ constraints: { ...constraints, max_load_height_mm: v } }),
  })
  const maxWeight = useNumberField({
    id: 'case-constraint-max-weight',
    store: 'case',
    canonical: constraints.max_gross_weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && patchInputs({ constraints: { ...constraints, max_gross_weight_kg: v } }),
  })
  const overhangLength = useNumberField({
    id: 'case-constraint-overhang-length',
    store: 'case',
    canonical: constraints.max_overhang_mm.length,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    blankValue: 0,
    errorMessage: 'Enter a non-negative number; blank means 0 (no overhang)',
    onValid: (v) => patchInputs({ constraints: { ...constraints, max_overhang_mm: { ...constraints.max_overhang_mm, length: v ?? 0 } } }),
  })
  const overhangWidth = useNumberField({
    id: 'case-constraint-overhang-width',
    store: 'case',
    canonical: constraints.max_overhang_mm.width,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    blankValue: 0,
    errorMessage: 'Enter a non-negative number; blank means 0 (no overhang)',
    onValid: (v) => patchInputs({ constraints: { ...constraints, max_overhang_mm: { ...constraints.max_overhang_mm, width: v ?? 0 } } }),
  })
  const underhangLength = useNumberField({
    id: 'case-constraint-underhang-length',
    store: 'case',
    canonical: constraints.max_underhang_mm.length,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a non-negative number, or leave blank for no limit',
    onValid: (v) => patchInputs({ constraints: { ...constraints, max_underhang_mm: { ...constraints.max_underhang_mm, length: v } } }),
  })
  const underhangWidth = useNumberField({
    id: 'case-constraint-underhang-width',
    store: 'case',
    canonical: constraints.max_underhang_mm.width,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a non-negative number, or leave blank for no limit',
    onValid: (v) => patchInputs({ constraints: { ...constraints, max_underhang_mm: { ...constraints.max_underhang_mm, width: v } } }),
  })
  const maxLayers = useNumberField({
    id: 'case-constraint-max-layers',
    store: 'case',
    canonical: constraints.max_layers,
    unitSystem,
    format: (v) => String(v),
    parse: (text) => {
      const trimmed = text.trim()
      if (trimmed === '') return null
      if (!/^\d+$/.test(trimmed)) return 'invalid'
      const n = Number(trimmed)
      return n >= 1 ? n : 'invalid'
    },
    allowNull: true,
    errorMessage: 'Enter a whole number ≥ 1, or leave blank for none',
    onValid: (v) => patchInputs({ constraints: { ...constraints, max_layers: v } }),
  })

  return (
    <fieldset data-testid="case-pallet-section">
      <legend>Pallet and constraints</legend>
      <PalletPicker pallet={pallet} onChange={(next) => patchInputs({ pallet: next })} errorScope="case" />
      <NumField id="case-constraint-max-height" label="Max load height" controller={maxHeight} />
      <NumField id="case-constraint-max-weight" label="Max gross weight" controller={maxWeight} />
      <NumField id="case-constraint-overhang-length" label="Overhang (length)" controller={overhangLength} />
      <NumField id="case-constraint-overhang-width" label="Overhang (width)" controller={overhangWidth} />
      <NumField id="case-constraint-underhang-length" label="Underhang (length)" controller={underhangLength} />
      <NumField id="case-constraint-underhang-width" label="Underhang (width)" controller={underhangWidth} />
      <NumField id="case-constraint-max-layers" label="Max layers" controller={maxLayers} />
    </fieldset>
  )
}

// --- Top level ----------------------------------------------------------------

/**
 * Case Designer left input panel (task W4, §8): Product, Case (with Advanced behind a
 * disclosure), Sizing tabs (Search/Fixed/My cases), Limits (behind a disclosure), and
 * Pallet and constraints (reuses slice 1's `PalletPicker`). `designError` is the latest
 * `/api/case-design` error (from `useCaseDesign`, owned by the App-level Case layout); a
 * 422 on `sizing` renders inline on the Search count field instead of a raw API error.
 */
export function CaseInputPanel({ designError }: { designError?: ApiError | null }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const limitsOpen = useCaseStore((s) => s.limitsOpen)
  const setLimitsOpen = useCaseStore((s) => s.setLimitsOpen)
  return (
    <div className="input-panel case-input-panel" data-testid="case-input-panel">
      <LevelStepper />
      <div id="case-section-product" tabIndex={-1}>
        <ProductSection unitSystem={unitSystem} />
      </div>
      <InnerCartonSection />
      <div id="case-section-case" tabIndex={-1}>
        <CaseSpecSection unitSystem={unitSystem} />
        <Disclosure id="case-advanced-fields" title="Advanced">
          <AdvancedSection unitSystem={unitSystem} />
        </Disclosure>
        <SizingSection unitSystem={unitSystem} designError={designError} />
        <Disclosure id="case-limits-fields" title="Limits" open={limitsOpen} onOpenChange={setLimitsOpen}>
          <CaseLimitsSection unitSystem={unitSystem} />
        </Disclosure>
      </div>
      <div id="case-section-pallet" tabIndex={-1}>
        <CasePalletConstraintsSection unitSystem={unitSystem} />
      </div>
    </div>
  )
}
