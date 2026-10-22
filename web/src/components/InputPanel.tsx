import { useEffect, useState } from 'react'
import { useAppStore } from '../state/store.ts'
import { inputsSchema } from '../lib/schema.ts'
import type { Inputs, Upright } from '../lib/schema.ts'
import { formatInputLength, formatInputWeight, parseLength, parseOptionalLength, parseWeight } from '../lib/units.ts'
import { useNumberField } from '../lib/useNumberField.ts'
import { PalletPicker } from './PalletPicker.tsx'
import { CasePresetPicker, matchesCurrent, type CasePresetDims } from './CasePresetPicker.tsx'

/** Combined zod issue message for a given field's dot-path in the current committed `inputs`. */
function zodIssueFor(inputs: Inputs, path: string): string | null {
  const result = inputsSchema.safeParse(inputs)
  if (result.success) return null
  const hit = result.error.issues.find((issue) => issue.path.join('.') === path)
  return hit?.message ?? null
}

function TextField({
  id,
  label,
  disabled,
  controller,
}: {
  id: string
  label: string
  disabled: boolean
  controller: ReturnType<typeof useNumberField>
}) {
  const errorId = `${id}-error`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        value={controller.text}
        disabled={disabled}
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

function CaseSection({ disabled }: { disabled: boolean }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const caseData = useAppStore((s) => s.inputs.case)
  const setInputs = useAppStore((s) => s.setInputs)
  const [preset, setPreset] = useState<{ dims: CasePresetDims; note: string } | null>(null)

  function applyPreset(dims: CasePresetDims, note: string | null) {
    setInputs((i) => ({ ...i, case: { ...i.case, length_mm: dims.length_mm, width_mm: dims.width_mm, height_mm: dims.height_mm ?? i.case.height_mm } }))
    setPreset(note ? { dims, note } : null)
  }

  // A manual field edit moves the case dims off the applied preset; the note should go with
  // it rather than keep describing a preset that's no longer selected (picker reverts to
  // "Custom" the same way via `matchesCurrent`).
  useEffect(() => {
    if (preset && !matchesCurrent(preset.dims, caseData)) setPreset(null)
  }, [caseData, preset])

  const length = useNumberField({
    id: 'case-length',
    canonical: caseData.length_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, case: { ...i.case, length_mm: v } })),
  })
  const width = useNumberField({
    id: 'case-width',
    canonical: caseData.width_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, case: { ...i.case, width_mm: v } })),
  })
  const height = useNumberField({
    id: 'case-height',
    canonical: caseData.height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, case: { ...i.case, height_mm: v } })),
  })
  const weight = useNumberField({
    id: 'case-weight',
    canonical: caseData.weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    errorMessage: 'Enter a positive number',
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, case: { ...i.case, weight_kg: v } })),
  })

  function toggleUpright(value: Upright) {
    const current = caseData.allowed_upright
    if (current.includes(value)) {
      if (current.length <= 1) return // allowed_upright must stay non-empty
      setInputs((i) => ({ ...i, case: { ...i.case, allowed_upright: current.filter((u) => u !== value) } }))
      return
    }
    setInputs((i) => ({ ...i, case: { ...i.case, allowed_upright: [...current, value] } }))
  }

  return (
    <fieldset data-testid="case-section">
      <legend>Case</legend>
      <CasePresetPicker target="outside" unitSystem={unitSystem} currentDims={caseData} disabled={disabled} onApply={applyPreset} />
      {preset && <p role="note">{preset.note}</p>}
      <TextField id="case-length" label="Length" disabled={disabled} controller={length} />
      <TextField id="case-width" label="Width" disabled={disabled} controller={width} />
      <TextField id="case-height" label="Height" disabled={disabled} controller={height} />
      <TextField id="case-weight" label="Weight" disabled={disabled} controller={weight} />
      {UPRIGHT_OPTIONS.map((o) => (
        <label key={o.value} htmlFor={`case-upright-${o.value}`}>
          <input
            id={`case-upright-${o.value}`}
            type="checkbox"
            disabled={disabled}
            checked={caseData.allowed_upright.includes(o.value)}
            onChange={() => toggleUpright(o.value)}
          />
          {o.label}
        </label>
      ))}
    </fieldset>
  )
}

function LimitsSection({ disabled }: { disabled: boolean }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const constraints = useAppStore((s) => s.inputs.constraints)
  const setInputs = useAppStore((s) => s.setInputs)

  const maxHeight = useNumberField({
    id: 'limit-max-height',
    canonical: constraints.max_load_height_mm,
    unitSystem,
    format: formatInputLength,
    parse: parseLength,
    errorMessage: 'Enter a positive number',
    crossCheck: (i) => zodIssueFor(i, 'constraints.max_load_height_mm'),
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_load_height_mm: v } })),
  })
  const maxWeight = useNumberField({
    id: 'limit-max-weight',
    canonical: constraints.max_gross_weight_kg,
    unitSystem,
    format: formatInputWeight,
    parse: parseWeight,
    errorMessage: 'Enter a positive number',
    crossCheck: (i) => zodIssueFor(i, 'constraints.max_gross_weight_kg'),
    onValid: (v) => v !== null && setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_gross_weight_kg: v } })),
  })
  const overhangLength = useNumberField({
    id: 'limit-overhang-length',
    canonical: constraints.max_overhang_mm.length,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    blankValue: 0,
    errorMessage: 'Enter a non-negative number; blank means 0 (no overhang)',
    onValid: (v) =>
      setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_overhang_mm: { ...i.constraints.max_overhang_mm, length: v ?? 0 } } })),
  })
  const overhangWidth = useNumberField({
    id: 'limit-overhang-width',
    canonical: constraints.max_overhang_mm.width,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    blankValue: 0,
    errorMessage: 'Enter a non-negative number; blank means 0 (no overhang)',
    onValid: (v) =>
      setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_overhang_mm: { ...i.constraints.max_overhang_mm, width: v ?? 0 } } })),
  })
  const underhangLength = useNumberField({
    id: 'limit-underhang-length',
    canonical: constraints.max_underhang_mm.length,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a non-negative number, or leave blank for no limit',
    onValid: (v) =>
      setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_underhang_mm: { ...i.constraints.max_underhang_mm, length: v } } })),
  })
  const underhangWidth = useNumberField({
    id: 'limit-underhang-width',
    canonical: constraints.max_underhang_mm.width,
    unitSystem,
    format: formatInputLength,
    parse: parseOptionalLength,
    allowNull: true,
    errorMessage: 'Enter a non-negative number, or leave blank for no limit',
    onValid: (v) =>
      setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_underhang_mm: { ...i.constraints.max_underhang_mm, width: v } } })),
  })
  const maxLayers = useNumberField({
    id: 'limit-max-layers',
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
    onValid: (v) => setInputs((i) => ({ ...i, constraints: { ...i.constraints, max_layers: v } })),
  })

  return (
    <fieldset data-testid="limits-section">
      <legend>Limits</legend>
      <TextField id="limit-max-height" label="Max load height" disabled={disabled} controller={maxHeight} />
      <TextField id="limit-max-weight" label="Max gross weight" disabled={disabled} controller={maxWeight} />
      <TextField id="limit-overhang-length" label="Overhang (length)" disabled={disabled} controller={overhangLength} />
      <TextField id="limit-overhang-width" label="Overhang (width)" disabled={disabled} controller={overhangWidth} />
      <TextField id="limit-underhang-length" label="Underhang (length)" disabled={disabled} controller={underhangLength} />
      <TextField id="limit-underhang-width" label="Underhang (width)" disabled={disabled} controller={underhangWidth} />
      <TextField id="limit-max-layers" label="Max layers" disabled={disabled} controller={maxLayers} />
    </fieldset>
  )
}

/** The left-hand input panel (§8): Case, Pallet, Limits. No props; reads/writes the store. */
export function InputPanel() {
  const readOnly = useAppStore((s) => s.readOnly)
  return (
    <div className="input-panel">
      <CaseSection disabled={readOnly} />
      <PalletPicker />
      <LimitsSection disabled={readOnly} />
    </div>
  )
}
