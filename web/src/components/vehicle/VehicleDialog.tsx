import { useEffect, useMemo, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import type { UnitSystem } from '../../lib/schema.ts'
import type { Vehicle } from '../../lib/vehicleSchema.ts'
import { parseWeight } from '../../lib/units.ts'
import { parseVehicleLength } from './vehicleUnits.ts'

type FieldKey = 'name' | 'insideLength' | 'insideWidth' | 'insideHeight' | 'doorWidth' | 'doorHeight' | 'payload'

type FormState = {
  name: string
  insideLength: string
  insideWidth: string
  insideHeight: string
  doorWidth: string
  doorHeight: string
  payload: string
}

const BLANK_FORM: FormState = { name: '', insideLength: '', insideWidth: '', insideHeight: '', doorWidth: '', doorHeight: '', payload: '' }


/** §6.1 ranges plus the door ≤ inside cross-check, in canonical mm/kg. Keys match `FieldKey`
 * (minus `name`, validated separately) so each message maps straight to its input's
 * `aria-describedby`. The cross-check for a door axis only fires once that axis's own range
 * check already passes (an out-of-range door dimension gets the range message, not the
 * cross-field one). */
export function validateVehicleDims(dims: {
  inside_mm: { length: number; width: number; height: number }
  door_mm: { width: number; height: number }
  max_payload_kg: number
}): Partial<Record<Exclude<FieldKey, 'name'>, string>> {
  const errors: Partial<Record<Exclude<FieldKey, 'name'>, string>> = {}
  const { inside_mm, door_mm, max_payload_kg } = dims

  if (!(inside_mm.length >= 1000 && inside_mm.length <= 20000)) errors.insideLength = 'Inside length must be between 1,000 and 20,000 mm.'
  if (!(inside_mm.width >= 1000 && inside_mm.width <= 3500)) errors.insideWidth = 'Inside width must be between 1,000 and 3,500 mm.'
  if (!(inside_mm.height >= 1000 && inside_mm.height <= 4500)) errors.insideHeight = 'Inside height must be between 1,000 and 4,500 mm.'

  if (!(door_mm.width >= 500 && door_mm.width <= 5000)) {
    errors.doorWidth = 'Door width must be between 500 and 5,000 mm.'
  } else if (door_mm.width > inside_mm.width) {
    errors.doorWidth = "Door width can't be more than the inside width."
  }

  if (!(door_mm.height >= 500 && door_mm.height <= 5000)) {
    errors.doorHeight = 'Door height must be between 500 and 5,000 mm.'
  } else if (door_mm.height > inside_mm.height) {
    errors.doorHeight = "Door height can't be more than the inside height."
  }

  if (!(max_payload_kg > 0 && max_payload_kg <= 60000)) errors.payload = 'Payload must be more than 0 and at most 60,000 kg.'

  return errors
}

type ParsedForm = {
  name: string
  insideLength: number | null
  insideWidth: number | null
  insideHeight: number | null
  doorWidth: number | null
  doorHeight: number | null
  payload: number | null
}

function parseForm(form: FormState, unitSystem: UnitSystem): ParsedForm {
  return {
    name: form.name.trim(),
    insideLength: parseVehicleLength(form.insideLength, unitSystem),
    insideWidth: parseVehicleLength(form.insideWidth, unitSystem),
    insideHeight: parseVehicleLength(form.insideHeight, unitSystem),
    doorWidth: parseVehicleLength(form.doorWidth, unitSystem),
    doorHeight: parseVehicleLength(form.doorHeight, unitSystem),
    payload: parseWeight(form.payload, unitSystem),
  }
}

function computeErrors(parsed: ParsedForm): Partial<Record<FieldKey, string>> {
  const errors: Partial<Record<FieldKey, string>> = {}
  if (parsed.name === '') errors.name = 'Enter a name'
  if (parsed.insideLength === null) errors.insideLength = 'Enter a positive number'
  if (parsed.insideWidth === null) errors.insideWidth = 'Enter a positive number'
  if (parsed.insideHeight === null) errors.insideHeight = 'Enter a positive number'
  if (parsed.doorWidth === null) errors.doorWidth = 'Enter a positive number'
  if (parsed.doorHeight === null) errors.doorHeight = 'Enter a positive number'
  if (parsed.payload === null) errors.payload = 'Enter a positive number'

  if (parsed.insideLength !== null && parsed.insideWidth !== null && parsed.insideHeight !== null && parsed.doorWidth !== null && parsed.doorHeight !== null && parsed.payload !== null) {
    Object.assign(
      errors,
      validateVehicleDims({
        inside_mm: { length: parsed.insideLength, width: parsed.insideWidth, height: parsed.insideHeight },
        door_mm: { width: parsed.doorWidth, height: parsed.doorHeight },
        max_payload_kg: parsed.payload,
      }),
    )
  }
  return errors
}

/**
 * New-vehicle dialog (spec §9 "On vehicle view", "New-vehicle dialog validates inline"):
 * name, inside dims, door and payload, mirroring `MyCasesDialog`'s focus trap and
 * Escape/Close/Cancel handling. Validation is inline per field via `aria-describedby`
 * (`computeErrors`/`validateVehicleDims`), covering every §6.1 range plus door ≤ inside on
 * both axes (copy pinned by the brief: "Door width can't be more than the inside width.").
 * Always produces a brand-new custom `Vehicle` (`kind: 'custom'`, `source: ''`, a fresh
 * `crypto.randomUUID()` key) — `VehiclePicker` decides whether/how to apply or save it.
 */
export function VehicleDialog({
  unitSystem,
  onSave,
  onClose,
}: {
  unitSystem: UnitSystem
  onSave: (v: Vehicle) => void
  onClose: () => void
}) {
  const [form, setForm] = useState<FormState>(BLANK_FORM)
  const [touched, setTouched] = useState<Partial<Record<FieldKey, boolean>>>({})
  const [submitAttempted, setSubmitAttempted] = useState(false)
  const dialogRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    dialogRef.current?.focus()
  }, [])

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        onClose()
        return
      }
      if (e.key !== 'Tab') return
      const dialog = dialogRef.current
      if (!dialog) return
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'),
      ).filter((el) => !el.hasAttribute('disabled'))
      if (focusable.length === 0) return
      const first = focusable[0]!
      const last = focusable[focusable.length - 1]!
      if (e.shiftKey) {
        if (document.activeElement === first || !dialog.contains(document.activeElement)) {
          e.preventDefault()
          last.focus()
        }
      } else {
        if (document.activeElement === last || !dialog.contains(document.activeElement)) {
          e.preventDefault()
          first.focus()
        }
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const parsed = useMemo(() => parseForm(form, unitSystem), [form, unitSystem])
  const errors = useMemo(() => computeErrors(parsed), [parsed])

  function shouldShow(key: FieldKey): boolean {
    return submitAttempted || touched[key] === true
  }

  function updateField(key: FieldKey, value: string) {
    setForm((prev) => ({ ...prev, [key]: value }))
    setTouched((prev) => ({ ...prev, [key]: true }))
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setSubmitAttempted(true)
    if (Object.keys(errors).length > 0) return

    onSave({
      key: crypto.randomUUID(),
      name: parsed.name,
      kind: 'custom',
      inside_mm: { length: parsed.insideLength!, width: parsed.insideWidth!, height: parsed.insideHeight! },
      door_mm: { width: parsed.doorWidth!, height: parsed.doorHeight! },
      max_payload_kg: parsed.payload!,
      source: '',
    })
  }

  function field(id: FieldKey, label: string, inputMode: 'text' | 'decimal' = 'decimal') {
    const errorId = `${id}-error`
    const error = shouldShow(id) ? errors[id] : undefined
    return (
      <div className="field" key={id}>
        <label htmlFor={id}>{label}</label>
        <input
          id={id}
          type="text"
          inputMode={inputMode}
          value={form[id as keyof FormState]}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          onChange={(e: ChangeEvent<HTMLInputElement>) => updateField(id, e.target.value)}
        />
        {error && (
          <p id={errorId} role="alert">
            {error}
          </p>
        )}
      </div>
    )
  }

  return (
    <div className="dialog-backdrop">
      <div role="dialog" aria-modal="true" aria-label="New vehicle" ref={dialogRef} tabIndex={-1} className="vehicle-dialog">
        <div className="vehicle-dialog-header">
          <h2>New vehicle</h2>
          <button type="button" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </div>
        <form onSubmit={handleSubmit}>
          {field('name', 'Name', 'text')}
          {field('insideLength', 'Inside length')}
          {field('insideWidth', 'Inside width')}
          {field('insideHeight', 'Inside height')}
          {field('doorWidth', 'Door width')}
          {field('doorHeight', 'Door height')}
          {field('payload', 'Payload')}
          <button type="submit">Save</button>
          <button type="button" onClick={onClose}>
            Cancel
          </button>
        </form>
      </div>
    </div>
  )
}
