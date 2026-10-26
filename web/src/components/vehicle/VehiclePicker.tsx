import { useEffect, useMemo, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useVehicles } from '../../lib/useVehicles.ts'
import { VEHICLE_GROUPS, VEHICLE_PRESETS, isEditedPreset } from '../../lib/vehicleDefaults.ts'
import type { Vehicle, VehicleSettings } from '../../lib/vehicleSchema.ts'
import type { CustomVehicle } from '../../lib/vehicleApi.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { formatInputLength, formatInputWeight, parseLength, parseWeight } from '../../lib/units.ts'
import { stableKey } from '../../lib/stableKey.ts'
import { VehicleDialog, validateVehicleDims } from './VehicleDialog.tsx'
import { formatVehicleLength, parseVehicleLength } from './vehicleUnits.ts'

const GROUP_NOTE = "Typical; check your equipment's spec plate"
const NEW_VEHICLE_VALUE = '__new__'
const CUSTOM_VALUE = '__custom__'
const NONE_VALUE = '__none__'

/** R7: a saved custom vehicle gets its own identity, `custom-<slug(name)>-<short id>`, so it
 * never collides with — or is mistaken for an edited version of — any preset's key. */
function slugify(name: string): string {
  const slug = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return slug || 'vehicle'
}

function freshCustomKey(name: string): string {
  return `custom-${slugify(name)}-${crypto.randomUUID().slice(0, 8)}`
}

type Option = { key: string; label: string; group: string; vehicle: Vehicle; custom: boolean; id?: string }

function presetOptions(): Option[] {
  return VEHICLE_GROUPS.flatMap((group) =>
    group.keys.map((key) => {
      const vehicle = VEHICLE_PRESETS.find((p) => p.key === key)!
      return { key: vehicle.key, label: vehicle.name, group: group.label, vehicle, custom: false }
    }),
  )
}

function customOptions(custom: CustomVehicle[]): Option[] {
  return custom.map((c) => {
    const { id, ...vehicle } = c
    return { key: `custom-${id}`, label: vehicle.name, group: 'My vehicles', vehicle, custom: true, id }
  })
}

/** A single dimension/payload field with its own local resync-on-external-change state
 * (mirrors `PalletPicker`'s `PalletDimensionField`, but local — this component is
 * store-agnostic, so there is no `useAppStore`/`useCaseStore` `fieldErrors` map to write
 * into; the error lives in this field's own `useState` instead). */
function VehicleNumberField({
  id,
  label,
  canonical,
  unitSystem,
  disabled,
  format,
  parse,
  onValid,
  externalError,
}: {
  id: string
  label: string
  canonical: number
  unitSystem: UnitSystem
  disabled: boolean
  format: (v: number, u: UnitSystem) => string
  parse: (text: string, u: UnitSystem) => number | null
  /** Returns whether the parent accepted (committed) the value — see the ref-sync note below. */
  onValid: (v: number) => boolean
  /** R7: the §6.1/door≤inside message for this field from the parent's `validateVehicleDims`
   * pass, shown (and wired to `aria-describedby`) only when this field's own text parses. */
  externalError?: string
}) {
  const [text, setText] = useState(() => format(canonical, unitSystem))
  const [error, setError] = useState<string | null>(null)
  const lastCanonicalRef = useRef(canonical)
  const lastUnitRef = useRef(unitSystem)

  useEffect(() => {
    if (canonical !== lastCanonicalRef.current || unitSystem !== lastUnitRef.current) {
      setText(format(canonical, unitSystem))
      setError(null)
      lastCanonicalRef.current = canonical
      lastUnitRef.current = unitSystem
    }
  }, [canonical, unitSystem, format])

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const v = parse(raw, unitSystem)
    if (v === null) {
      setError('Enter a positive number')
      return
    }
    setError(null)
    // Only adopt `v` as "the last value we told the parent about" when the parent actually
    // committed it (passed validation and called onChange) — otherwise the canonical prop
    // never changes, and prematurely moving this ref would make the next render's resync
    // check (above) think the prop changed and wipe the user's still-invalid-but-in-progress
    // text back to the old canonical mid-keystroke (the same class of bug the mid-TDD note
    // in the report describes for the always-commits case).
    if (onValid(v)) lastCanonicalRef.current = v
  }

  function handleBlur() {
    const v = parse(text, unitSystem)
    if (v !== null) setText(format(v, unitSystem))
  }

  const shownError = error ?? externalError ?? null
  const errorId = `${id}-error`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        value={text}
        disabled={disabled}
        aria-invalid={shownError ? true : undefined}
        aria-describedby={shownError ? errorId : undefined}
        onChange={handleChange}
        onBlur={handleBlur}
      />
      {shownError && (
        <p id={errorId} role="alert">
          {shownError}
        </p>
      )}
    </div>
  )
}

/** The gap field (spec §9 Controls): decimal mm/in (not ft-in, unlike the dims fields above) — blank commits 0. */
function GapField({
  unitSystem,
  disabled,
  gapMm,
  onChange,
}: {
  unitSystem: UnitSystem
  disabled: boolean
  gapMm: number
  onChange: (v: number) => void
}) {
  const [text, setText] = useState(() => formatInputLength(gapMm, unitSystem))
  const [error, setError] = useState<string | null>(null)
  const lastGapRef = useRef(gapMm)
  const lastUnitRef = useRef(unitSystem)

  useEffect(() => {
    if (gapMm !== lastGapRef.current || unitSystem !== lastUnitRef.current) {
      setText(formatInputLength(gapMm, unitSystem))
      setError(null)
      lastGapRef.current = gapMm
      lastUnitRef.current = unitSystem
    }
  }, [gapMm, unitSystem])

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    if (raw.trim() === '') {
      setError(null)
      lastGapRef.current = 0
      onChange(0)
      return
    }
    const v = parseLength(raw, unitSystem)
    if (v === null) {
      setError('Enter a non-negative number')
      return
    }
    setError(null)
    lastGapRef.current = v
    onChange(v)
  }

  const errorId = 'vehicle-gap-error'
  return (
    <div className="field">
      <label htmlFor="vehicle-gap">Gap between pallets</label>
      <input
        id="vehicle-gap"
        type="text"
        inputMode="decimal"
        value={text}
        disabled={disabled}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        onChange={handleChange}
      />
      {error && (
        <p id={errorId} role="alert">
          {error}
        </p>
      )}
    </div>
  )
}

/**
 * Vehicle picker (spec §9 "On vehicle view", §6.1, §6.3): a native `<select>` grouped
 * Containers / US trailers / EU trailers / My vehicles, plus "New vehicle…"; editable
 * inside/door/payload fields for the project's own copy; "Save as my vehicle", a gap
 * field and "Allow turned pallets". Store-agnostic (`value`/`onChange` only) so both the
 * pallet tool and the Case Designer can bind it to their own store, mirroring
 * `PalletPicker`/`CasePresetPicker`. Editing a field never renames the vehicle (unlike
 * `PalletPicker`'s auto-rename to "Custom") — staying on the preset's `key` is what lets
 * `isEditedPreset` (W1) recognize the edit and switch the option text to "<name> (edited)"
 * with "edited from <source>" (spec §9), which only applies to presets, never custom
 * vehicles (matching `isEditedPreset`'s own preset-only scope). Deleting the selected
 * custom vehicle sets `value` to `null` (brief requirement) rather than leaving a
 * dangling reference to a now-deleted entry.
 */
export function VehiclePicker({
  value,
  onChange,
  unitSystem,
  disabled = false,
}: {
  value: VehicleSettings | null
  onChange: (v: VehicleSettings | null) => void
  unitSystem: UnitSystem
  disabled?: boolean
}) {
  const { data, createVehicle, deleteVehicle } = useVehicles()
  const [dialogOpen, setDialogOpen] = useState(false)
  // R7: the picker's inline edit fields run the same `validateVehicleDims` as the dialog;
  // keyed the same as `FieldKey` (minus 'name') so each message wires to its field's own
  // `aria-describedby`, same scheme as `VehicleDialog`'s `errors`.
  const [dimErrors, setDimErrors] = useState<ReturnType<typeof validateVehicleDims>>({})

  const custom = data?.custom
  const options: Option[] = useMemo(() => [...presetOptions(), ...customOptions(custom ?? [])], [custom])

  const exactMatch = value ? options.find((o) => stableKey(o.vehicle) === stableKey(value.vehicle)) : undefined
  const presetByKey = value ? VEHICLE_PRESETS.find((p) => p.key === value.vehicle.key) : undefined
  const edited = value ? isEditedPreset(value.vehicle) : false

  const selectValue = !value ? NONE_VALUE : exactMatch ? exactMatch.key : CUSTOM_VALUE

  function selectVehicle(vehicle: Vehicle) {
    setDimErrors({})
    onChange({
      vehicle,
      gap_mm: value?.gap_mm ?? 0,
      allow_rotation: value?.allow_rotation ?? true,
      rank_by_vehicle: value?.rank_by_vehicle ?? false,
    })
  }

  function handleSelectChange(e: ChangeEvent<HTMLSelectElement>) {
    const next = e.target.value
    if (next === NEW_VEHICLE_VALUE) {
      setDialogOpen(true)
      return
    }
    if (next === NONE_VALUE) {
      setDimErrors({})
      onChange(null)
      return
    }
    const option = options.find((o) => o.key === next)
    if (!option) return
    selectVehicle(option.vehicle)
  }

  /** R7: validates the candidate (current vehicle + this patch) with the dialog's own
   * `validateVehicleDims` before committing. While it's invalid, this only updates
   * `dimErrors` (so the offending field(s) show their inline message) and returns `false`
   * without calling `onChange` — the project's copy never receives an out-of-range or
   * door>inside vehicle. Returns whether it committed, so each field's own resync-tracking
   * ref (see `VehicleNumberField`) knows whether the parent actually adopted the value. */
  function editDims(patch: { inside_mm?: Partial<Vehicle['inside_mm']>; door_mm?: Partial<Vehicle['door_mm']>; max_payload_kg?: number }): boolean {
    if (!value) return false
    const vehicle: Vehicle = {
      ...value.vehicle,
      ...(patch.max_payload_kg !== undefined ? { max_payload_kg: patch.max_payload_kg } : {}),
      inside_mm: { ...value.vehicle.inside_mm, ...patch.inside_mm },
      door_mm: { ...value.vehicle.door_mm, ...patch.door_mm },
    }
    const errors = validateVehicleDims({ inside_mm: vehicle.inside_mm, door_mm: vehicle.door_mm, max_payload_kg: vehicle.max_payload_kg })
    setDimErrors(errors)
    if (Object.keys(errors).length > 0) return false
    onChange({ ...value, vehicle })
    return true
  }

  function handleSave() {
    if (!value) return
    // R7: a fresh `custom-<slug(name)>-<short id>` key and `kind: 'custom'` so this never
    // shows as "<preset> (edited)" — `VEHICLE_PRESETS.find(p => p.key === …)` (above) can no
    // longer match a preset's key, however close the dims are to one. `source` follows the
    // Wire Formats rule ("source is "" for custom vehicles"), same as `VehicleDialog`'s own
    // new-vehicle path.
    const saved: Vehicle = { ...value.vehicle, key: freshCustomKey(value.vehicle.name), kind: 'custom', source: '' }
    createVehicle(saved)
    // The picker now shows the just-saved vehicle itself, not the (possibly edited) preset
    // or custom entry it was saved from.
    selectVehicle(saved)
  }

  function handleDelete() {
    if (!value || !exactMatch?.custom || !exactMatch.id) return
    deleteVehicle(exactMatch.id)
    setDimErrors({})
    onChange(null)
  }

  function handleDialogSave(vehicle: Vehicle) {
    setDialogOpen(false)
    selectVehicle(vehicle)
  }

  const sourceNote = !value || !presetByKey ? null : edited ? `edited from ${presetByKey.source}` : presetByKey.source

  const groups = ['Containers', 'US trailers', 'EU trailers', 'My vehicles']

  return (
    <fieldset data-testid="vehicle-section" className="vehicle-section">
      <legend>Vehicle</legend>
      <div className="field vehicle-select-field">
        <label htmlFor="vehicle-select">Vehicle</label>
        <select id="vehicle-select" value={selectValue} disabled={disabled} onChange={handleSelectChange}>
          {!value && <option value={NONE_VALUE}>No vehicle</option>}
          <option value={NEW_VEHICLE_VALUE}>New vehicle…</option>
          {selectValue === CUSTOM_VALUE && (
            <option value={CUSTOM_VALUE}>{presetByKey && edited ? `${presetByKey.name} (edited)` : value!.vehicle.name}</option>
          )}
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
      {/* Presentational grouping only (round-2 D1 fix): the "Typical…" note and the
          source/edited note collapse onto one small muted line instead of two full-width
          paragraphs — no text/aria change, just a wrapper + CSS. */}
      <div className="vehicle-notes">
        <p>{GROUP_NOTE}</p>
        {sourceNote && <p>{sourceNote}</p>}
      </div>

      {value && (
        <>
          {/* Presentational wrapper only: lays the six dimension/door/payload fields out as
              a compact multi-column grid instead of one tall stacked column (round-2 D1 fix). */}
          <div className="vehicle-dims-grid">
            <VehicleNumberField
              id="vehicle-inside-length"
              label="Inside length"
              canonical={value.vehicle.inside_mm.length}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatVehicleLength}
              parse={parseVehicleLength}
              onValid={(v) => editDims({ inside_mm: { length: v } })}
              externalError={dimErrors.insideLength}
            />
            <VehicleNumberField
              id="vehicle-inside-width"
              label="Inside width"
              canonical={value.vehicle.inside_mm.width}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatVehicleLength}
              parse={parseVehicleLength}
              onValid={(v) => editDims({ inside_mm: { width: v } })}
              externalError={dimErrors.insideWidth}
            />
            <VehicleNumberField
              id="vehicle-inside-height"
              label="Inside height"
              canonical={value.vehicle.inside_mm.height}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatVehicleLength}
              parse={parseVehicleLength}
              onValid={(v) => editDims({ inside_mm: { height: v } })}
              externalError={dimErrors.insideHeight}
            />
            <VehicleNumberField
              id="vehicle-door-width"
              label="Door width"
              canonical={value.vehicle.door_mm.width}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatVehicleLength}
              parse={parseVehicleLength}
              onValid={(v) => editDims({ door_mm: { width: v } })}
              externalError={dimErrors.doorWidth}
            />
            <VehicleNumberField
              id="vehicle-door-height"
              label="Door height"
              canonical={value.vehicle.door_mm.height}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatVehicleLength}
              parse={parseVehicleLength}
              onValid={(v) => editDims({ door_mm: { height: v } })}
              externalError={dimErrors.doorHeight}
            />
            <VehicleNumberField
              id="vehicle-payload"
              label="Payload"
              canonical={value.vehicle.max_payload_kg}
              unitSystem={unitSystem}
              disabled={disabled}
              format={formatInputWeight}
              parse={parseWeight}
              onValid={(v) => editDims({ max_payload_kg: v })}
              externalError={dimErrors.payload}
            />
          </div>

          <div className="vehicle-picker-actions">
            <button type="button" disabled={disabled} onClick={handleSave}>
              Save as my vehicle
            </button>
            <button type="button" disabled={disabled || !exactMatch?.custom} onClick={handleDelete}>
              Delete
            </button>
          </div>

          <div className="vehicle-gap-field">
            <GapField unitSystem={unitSystem} disabled={disabled} gapMm={value.gap_mm} onChange={(v) => onChange({ ...value, gap_mm: v })} />
          </div>

          <label className="vehicle-turned-label">
            <input
              type="checkbox"
              checked={value.allow_rotation}
              disabled={disabled}
              onChange={(e) => onChange({ ...value, allow_rotation: e.target.checked })}
            />
            Allow turned pallets
          </label>
        </>
      )}

      {dialogOpen && <VehicleDialog unitSystem={unitSystem} onSave={handleDialogSave} onClose={() => setDialogOpen(false)} />}
    </fieldset>
  )
}
