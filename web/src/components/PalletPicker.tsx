import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useAppStore } from '../state/store.ts'
import { createPallet, deletePallet, getPallets } from '../lib/api.ts'
import type { CustomPallet, PresetPallet } from '../lib/api.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'
import { formatInputLength, formatInputWeight, parseLength, parseWeight } from '../lib/units.ts'
import type { UnitSystem } from '../lib/schema.ts'

type PalletOption = {
  key: string
  id?: string
  name: string
  length_mm: number
  width_mm: number
  height_mm: number
  weight_kg: number
  custom: boolean
}

type Outcome = { ok: true; value: number } | { ok: false }

/** `getPallets()`, falling back to the built-in presets (§4.4) if the request fails. */
async function fetchPalletsOrFallback(): Promise<{ presets: PresetPallet[]; custom: CustomPallet[] }> {
  try {
    return await getPallets()
  } catch {
    return {
      presets: FALLBACK_PALLETS.map((p, i) => ({ key: `fallback-${i}`, ...p })),
      custom: [],
    }
  }
}

/** Local text-field controller: tracks raw text, parses on change, reformats only on blur. */
function useDimensionField(opts: {
  id: string
  canonical: number
  unitSystem: UnitSystem
  format: (v: number, u: UnitSystem) => string
  parse: (text: string, u: UnitSystem) => number | null
  errorMessage: string
  onValid: (value: number) => void
}) {
  const { id, canonical, unitSystem, format, parse, errorMessage, onValid } = opts
  const setFieldError = useAppStore((s) => s.setFieldError)
  const fieldErrors = useAppStore((s) => s.fieldErrors)

  const [text, setText] = useState(() => format(canonical, unitSystem))
  const lastCanonicalRef = useRef(canonical)
  const lastUnitRef = useRef(unitSystem)

  useEffect(() => {
    if (canonical !== lastCanonicalRef.current || unitSystem !== lastUnitRef.current) {
      setText(format(canonical, unitSystem))
      lastCanonicalRef.current = canonical
      lastUnitRef.current = unitSystem
    }
  }, [canonical, unitSystem, format])

  function parseOutcome(raw: string): Outcome {
    const v = parse(raw, unitSystem)
    return v === null ? { ok: false } : { ok: true, value: v }
  }

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const outcome = parseOutcome(raw)
    if (!outcome.ok) {
      setFieldError(id, errorMessage)
      return
    }
    setFieldError(id, null)
    lastCanonicalRef.current = outcome.value
    onValid(outcome.value)
  }

  function onBlur() {
    const outcome = parseOutcome(text)
    if (outcome.ok) setText(format(outcome.value, unitSystem))
  }

  return { text, onChange, onBlur, error: fieldErrors[id] }
}

function PalletDimensionField({
  id,
  label,
  canonical,
  unitSystem,
  disabled,
  kind,
  onValid,
}: {
  id: string
  label: string
  canonical: number
  unitSystem: UnitSystem
  disabled: boolean
  kind: 'length' | 'weight'
  onValid: (v: number) => void
}) {
  const field = useDimensionField({
    id,
    canonical,
    unitSystem,
    format: kind === 'length' ? formatInputLength : formatInputWeight,
    parse: kind === 'length' ? parseLength : parseWeight,
    errorMessage: 'Enter a positive number',
    onValid,
  })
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

/** Pallet section (§8): preset/custom picker plus editable dims and weight (ruling c). */
export function PalletPicker() {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const pallet = useAppStore((s) => s.inputs.pallet)
  const setInputs = useAppStore((s) => s.setInputs)
  const readOnly = useAppStore((s) => s.readOnly)
  const queryClient = useQueryClient()

  const { data } = useQuery({ queryKey: ['pallets'], queryFn: fetchPalletsOrFallback })

  const options: PalletOption[] = [
    ...(data?.presets ?? FALLBACK_PALLETS.map((p, i) => ({ key: `fallback-${i}`, ...p }))).map((p) => ({ ...p, custom: false })),
    ...(data?.custom ?? []).map((p) => ({ ...p, key: `custom-${p.id}`, custom: true })),
  ]

  const selectedOption = options.find(
    (o) =>
      o.name === pallet.name &&
      o.length_mm === pallet.length_mm &&
      o.width_mm === pallet.width_mm &&
      o.height_mm === pallet.height_mm &&
      o.weight_kg === pallet.weight_kg,
  )
  const selectValue = selectedOption?.key ?? '__custom__'

  const saveMutation = useMutation({
    mutationFn: createPallet,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['pallets'] }),
  })

  const deleteMutation = useMutation({
    mutationFn: deletePallet,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['pallets'] }),
  })

  function selectPallet(e: ChangeEvent<HTMLSelectElement>) {
    const option = options.find((o) => o.key === e.target.value)
    if (!option) return
    setInputs((i) => ({
      ...i,
      pallet: {
        name: option.name,
        length_mm: option.length_mm,
        width_mm: option.width_mm,
        height_mm: option.height_mm,
        weight_kg: option.weight_kg,
      },
    }))
  }

  function editDimension(patch: Partial<{ length_mm: number; width_mm: number; height_mm: number; weight_kg: number }>) {
    setInputs((i) => ({ ...i, pallet: { ...i.pallet, ...patch, name: 'Custom' } }))
  }

  function handleSave() {
    const name =
      pallet.name === 'Custom'
        ? `Custom ${formatInputLength(pallet.length_mm, unitSystem)}×${formatInputLength(pallet.width_mm, unitSystem)}`
        : pallet.name
    saveMutation.mutate({
      name,
      length_mm: pallet.length_mm,
      width_mm: pallet.width_mm,
      height_mm: pallet.height_mm,
      weight_kg: pallet.weight_kg,
    })
  }

  function handleDelete() {
    if (selectedOption?.custom && selectedOption.id) {
      deleteMutation.mutate(selectedOption.id)
    }
  }

  return (
    <fieldset data-testid="pallet-section">
      <legend>Pallet</legend>
      <div className="field">
        <label htmlFor="pallet-select">Pallet</label>
        <select id="pallet-select" value={selectValue} disabled={readOnly} onChange={selectPallet}>
          {selectValue === '__custom__' && <option value="__custom__">{pallet.name}</option>}
          {options.map((o) => (
            <option key={o.key} value={o.key}>
              {o.name}
            </option>
          ))}
        </select>
      </div>
      <PalletDimensionField
        id="pallet-length"
        label="Length"
        canonical={pallet.length_mm}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="length"
        onValid={(v) => editDimension({ length_mm: v })}
      />
      <PalletDimensionField
        id="pallet-width"
        label="Width"
        canonical={pallet.width_mm}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="length"
        onValid={(v) => editDimension({ width_mm: v })}
      />
      <PalletDimensionField
        id="pallet-height"
        label="Height"
        canonical={pallet.height_mm}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="length"
        onValid={(v) => editDimension({ height_mm: v })}
      />
      <PalletDimensionField
        id="pallet-weight"
        label="Weight"
        canonical={pallet.weight_kg}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="weight"
        onValid={(v) => editDimension({ weight_kg: v })}
      />
      <button type="button" disabled={readOnly} onClick={handleSave}>
        Save as custom pallet
      </button>
      <button type="button" disabled={readOnly || !selectedOption?.custom} onClick={handleDelete}>
        Delete
      </button>
    </fieldset>
  )
}
