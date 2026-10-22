import type { ChangeEvent } from 'react'
import { CASE_PRESETS, RSC_C_MM } from '../lib/caseDefaults.ts'
import { useSavedCases } from '../lib/useSavedCases.ts'
import type { CustomCase } from '../lib/caseSchema.ts'
import type { UnitSystem } from '../lib/schema.ts'

/** The "fill my case dims" shape the picker hands back to its caller (§4.3a). `height_mm: null`
 * means "a plan-only size was picked — leave the current height as-is". */
export type CasePresetDims = { length_mm: number; width_mm: number; height_mm: number | null }

type Basis = 'inside' | 'outside'

type Group = 'ISO modular' | 'Common US stock sizes' | 'My cases'

type Option = { key: string; label: string; group: Group; dims: CasePresetDims; note: string | null }

const RSC_C_NOTE = 'Outside estimated from the nominal inside size (RSC, C flute); edit to match your box'
const PLAN_ONLY_NOTE = 'ISO sizes set length and width only; height kept'

function toOutside(dims: { length: number; width: number; height: number }): CasePresetDims {
  return { length_mm: dims.length + RSC_C_MM.length, width_mm: dims.width + RSC_C_MM.width, height_mm: dims.height + RSC_C_MM.height }
}

function toInside(dims: { length: number; width: number; height: number }): CasePresetDims {
  return { length_mm: dims.length - RSC_C_MM.length, width_mm: dims.width - RSC_C_MM.width, height_mm: dims.height - RSC_C_MM.height }
}

/** Converts a known-basis dims triple to `target`'s basis; a no-op when they already match. */
function convertTo(target: Basis, from: Basis, dims: { length: number; width: number; height: number }): CasePresetDims {
  if (from === target) return { length_mm: dims.length, width_mm: dims.width, height_mm: dims.height }
  return from === 'inside' ? toOutside(dims) : toInside(dims)
}

/** Like `convertTo`, but for a plan-only (height-less) preset: converts length/width only. */
function convertLengthWidth(target: Basis, from: Basis, length: number, width: number): { length_mm: number; width_mm: number } {
  if (from === target) return { length_mm: length, width_mm: width }
  const sign = from === 'inside' ? 1 : -1
  return { length_mm: length + sign * RSC_C_MM.length, width_mm: width + sign * RSC_C_MM.width }
}

function standardOptions(target: Basis): Option[] {
  return CASE_PRESETS.map((p) => {
    if (p.height_mm === null) {
      const { length_mm, width_mm } = convertLengthWidth(target, p.basis, p.length_mm, p.width_mm)
      return { key: p.key, label: p.name, group: 'ISO modular', dims: { length_mm, width_mm, height_mm: null }, note: PLAN_ONLY_NOTE }
    }
    if (p.basis === target) {
      return { key: p.key, label: p.name, group: 'Common US stock sizes', dims: { length_mm: p.length_mm, width_mm: p.width_mm, height_mm: p.height_mm }, note: null }
    }
    return {
      key: p.key,
      label: p.name,
      group: 'Common US stock sizes',
      dims: convertTo(target, p.basis, { length: p.length_mm, width: p.width_mm, height: p.height_mm }),
      note: RSC_C_NOTE,
    }
  })
}

function myCaseOptions(cases: CustomCase[], target: Basis): Option[] {
  return cases.map((c) => ({
    key: `case-${c.id}`,
    label: `${c.name} (${c.basis})`,
    group: 'My cases',
    dims: c.basis === target ? { length_mm: c.dims_mm.length, width_mm: c.dims_mm.width, height_mm: c.dims_mm.height } : convertTo(target, c.basis, c.dims_mm),
    note: c.basis === target ? null : RSC_C_NOTE,
  }))
}

/** Whether `dims` (a preset's dims, possibly plan-only with `height_mm: null`) matches the
 * caller's current dims — exported so callers (e.g. `InputPanel`) can detect, without
 * duplicating this logic, when a manual edit has moved the dims off the applied preset. */
export function matchesCurrent(dims: CasePresetDims, current: { length_mm: number; width_mm: number; height_mm: number }): boolean {
  return dims.length_mm === current.length_mm && dims.width_mm === current.width_mm && (dims.height_mm === null || dims.height_mm === current.height_mm)
}

/** Standard case-size dropdown (§4.3a, §8): ISO modular, US stock, and "My cases" groups.
 * `target="outside"` is the slice 1 pallet tool's usage; `target="inside"` is the Case
 * Designer's Fixed sizing (task W4), which lets the user size by either basis. `disabled`
 * mirrors `PalletPicker`'s read-only guard: shared/view-only projects must not be able to
 * change the case preset either. */
export function CasePresetPicker({
  target,
  onApply,
  currentDims,
  disabled = false,
}: {
  target: Basis
  onApply: (dims: CasePresetDims, note: string | null) => void
  currentDims: { length_mm: number; width_mm: number; height_mm: number }
  unitSystem: UnitSystem
  disabled?: boolean
}) {
  const { data: savedCases } = useSavedCases()
  const options: Option[] = [...standardOptions(target), ...myCaseOptions(savedCases ?? [], target)]
  const selected = options.find((o) => matchesCurrent(o.dims, currentDims))
  const selectValue = selected?.key ?? '__custom__'

  function handleChange(e: ChangeEvent<HTMLSelectElement>) {
    const option = options.find((o) => o.key === e.target.value)
    if (!option) return
    onApply(option.dims, option.note)
  }

  const groups: Group[] = ['ISO modular', 'Common US stock sizes', 'My cases']

  return (
    <div className="field">
      <label htmlFor="case-preset-select">Standard case size</label>
      <select id="case-preset-select" value={selectValue} disabled={disabled} onChange={handleChange}>
        {selectValue === '__custom__' && <option value="__custom__">Custom</option>}
        {groups.map((group) => {
          const inGroup = options.filter((o) => o.group === group)
          if (inGroup.length === 0) return null
          return (
            <optgroup key={group} label={group}>
              {inGroup.map((o) => (
                <option key={o.key} value={o.key}>
                  {o.label}
                </option>
              ))}
            </optgroup>
          )
        })}
      </select>
    </div>
  )
}
