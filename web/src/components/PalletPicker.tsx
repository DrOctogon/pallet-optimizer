import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { ChangeEvent } from 'react'
import { useAppStore } from '../state/store.ts'
import { createPallet, deletePallet, getPallets } from '../lib/api.ts'
import type { CustomPallet, PresetPallet } from '../lib/api.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'
import type { PalletLike } from '../lib/defaults.ts'
import { formatInputLength, formatInputWeight, parseLength, parseWeight } from '../lib/units.ts'
import type { UnitSystem } from '../lib/schema.ts'
import { useNumberField } from '../lib/useNumberField.ts'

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

function PalletDimensionField({
  id,
  label,
  canonical,
  unitSystem,
  disabled,
  kind,
  errorScope,
  onValid,
}: {
  id: string
  label: string
  canonical: number
  unitSystem: UnitSystem
  disabled: boolean
  kind: 'length' | 'weight'
  errorScope: 'app' | 'case'
  onValid: (v: number) => void
}) {
  const field = useNumberField({
    id,
    canonical,
    unitSystem,
    format: kind === 'length' ? formatInputLength : formatInputWeight,
    parse: kind === 'length' ? parseLength : parseWeight,
    errorMessage: 'Enter a positive number',
    store: errorScope,
    onValid: (v) => v !== null && onValid(v),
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

/**
 * Pallet section (§8): preset/custom picker plus editable dims and weight (ruling c).
 *
 * `pallet`/`onChange` (concerns follow-up, task W4) let a caller — Case Designer's
 * "Pallet and constraints" section — bind this to its own store instead of slice 1's
 * `useAppStore.inputs.pallet`. Omitted, both default to the original slice-1 behaviour
 * byte-for-byte: reading/writing `useAppStore.inputs.pallet` directly. `errorScope`
 * routes each dimension field's own local syntax-error bookkeeping the same way (default
 * `'app'`), so a Case-mode pallet typo can never block slice 1's `useSolve` gate, and a
 * slice-1 pallet typo can never block Case Designer behaviour.
 */
export function PalletPicker({
  pallet: palletProp,
  onChange,
  errorScope = 'app',
}: {
  pallet?: PalletLike
  onChange?: (pallet: PalletLike) => void
  errorScope?: 'app' | 'case'
} = {}) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const appPallet = useAppStore((s) => s.inputs.pallet)
  const setAppInputs = useAppStore((s) => s.setInputs)
  const readOnly = useAppStore((s) => s.readOnly)
  const queryClient = useQueryClient()

  const pallet = palletProp ?? appPallet
  const setPallet = onChange ?? ((next: PalletLike) => setAppInputs((i) => ({ ...i, pallet: next })))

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
    setPallet({
      name: option.name,
      length_mm: option.length_mm,
      width_mm: option.width_mm,
      height_mm: option.height_mm,
      weight_kg: option.weight_kg,
    })
  }

  function editDimension(patch: Partial<{ length_mm: number; width_mm: number; height_mm: number; weight_kg: number }>) {
    setPallet({ ...pallet, ...patch, name: 'Custom' })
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
        errorScope={errorScope}
        onValid={(v) => editDimension({ length_mm: v })}
      />
      <PalletDimensionField
        id="pallet-width"
        label="Width"
        canonical={pallet.width_mm}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="length"
        errorScope={errorScope}
        onValid={(v) => editDimension({ width_mm: v })}
      />
      <PalletDimensionField
        id="pallet-height"
        label="Height"
        canonical={pallet.height_mm}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="length"
        errorScope={errorScope}
        onValid={(v) => editDimension({ height_mm: v })}
      />
      <PalletDimensionField
        id="pallet-weight"
        label="Weight"
        canonical={pallet.weight_kg}
        unitSystem={unitSystem}
        disabled={readOnly}
        kind="weight"
        errorScope={errorScope}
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
