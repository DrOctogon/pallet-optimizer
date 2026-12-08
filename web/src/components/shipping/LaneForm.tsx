import { useState } from 'react'
import type { ChangeEvent } from 'react'
import type { LaneDraft } from '../../state/shippingStore.ts'
import type { Accessorial, SavedLane, SavedLaneIn } from '../../lib/shippingSchema.ts'

const ZIP_PATTERN = /^\d{5}(-\d{4})?$/

/** `YYYY-MM-DD` for `date`, in local time (never UTC — `toISOString` would shift the date
 * near midnight for users west of UTC). */
function isoDate(date: Date): string {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

/** The ship-date window is today through today + 30 days inclusive (spec §4.3 validation).
 * `today` is injectable for tests; defaults to the real clock. Shared by both the parcel
 * ship-date and the freight pickup-date field (same rule, spec §4.3). */
export function shipDateWindow(today: Date = new Date()): { min: string; max: string } {
  const max = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 30)
  return { min: isoDate(today), max: isoDate(max) }
}

export type LaneFormVariant = 'parcel' | 'freight'

export type LaneErrors = { from_zip?: string; to_zip?: string; ship_date?: string }

/** Validates a lane draft against spec §4.3's ZIP pattern and ship/pickup-date window.
 * Returns an empty object when everything is valid (so `Object.keys(validateLane(...))
 * .length === 0` is the "can quote" gate). `variant` picks which date field to read
 * (`ship_date` for parcel, `pickup_date` for freight, spec §1.2/§1.3) — both share the same
 * window rule and the same `ship_date` error key, since only one of the two date fields is
 * ever shown at once. */
export function validateLane(lane: LaneDraft, today: Date = new Date(), variant: LaneFormVariant = 'parcel'): LaneErrors {
  const errors: LaneErrors = {}
  if (!ZIP_PATTERN.test(lane.from_zip)) errors.from_zip = 'Enter a 5-digit ZIP code (e.g. 93101)'
  if (!ZIP_PATTERN.test(lane.to_zip)) errors.to_zip = 'Enter a 5-digit ZIP code (e.g. 10001)'
  const { min, max } = shipDateWindow(today)
  const dateLabel = variant === 'freight' ? 'pickup' : 'ship'
  const date = (variant === 'freight' ? lane.pickup_date : lane.ship_date) ?? null
  if (!date) {
    errors.ship_date = `Choose a ${dateLabel} date`
  } else if (date < min || date > max) {
    errors.ship_date = `${dateLabel === 'pickup' ? 'Pickup' : 'Ship'} date must be between ${min} and ${max}`
  }
  return errors
}

const ACCESSORIAL_OPTIONS: { value: Accessorial; label: string }[] = [
  { value: 'liftgate_pickup', label: 'Liftgate pickup' },
  { value: 'liftgate_delivery', label: 'Liftgate delivery' },
  { value: 'residential_delivery', label: 'Residential delivery' },
  { value: 'limited_access_pickup', label: 'Limited-access pickup' },
  { value: 'limited_access_delivery', label: 'Limited-access delivery' },
  { value: 'inside_delivery', label: 'Inside delivery' },
  { value: 'appointment', label: 'Appointment' },
]

export type LaneFormProps = {
  lane: LaneDraft
  onChange: (lane: LaneDraft) => void
  hazmat: boolean
  onHazmatChange: (hazmat: boolean) => void
  savedLanes: SavedLane[]
  onPickSavedLane: (lane: SavedLane) => void
  onSaveLane: (input: SavedLaneIn) => void
  isSaving?: boolean
  /** 'parcel' (default, task 13 behaviour: ship date + "Residential destination") or
   * 'freight' (spec §1.3: pickup date + the 7 accessorial checkboxes, no single residential
   * checkbox since `residential_delivery` is one of the accessorials). */
  variant?: LaneFormVariant
}

/**
 * The lane form, shared by the case designer's parcel quote (spec §1.2 "Quote this case",
 * §1.5 "Saved lanes") and the Pallet/Mixed freight quote (spec §1.3 "Get freight quotes"):
 * ship-from/ship-to ZIP, a date field (ship date or pickup date depending on `variant`), the
 * parcel variant's "Residential destination" checkbox or the freight variant's 7 accessorial
 * checkboxes, "Hazmat contents", and a saved-lane picker with "Save lane". A pure controlled
 * component — no data fetching of its own — so it can be unit tested without a TanStack Query
 * provider; the owning panel (`ShippingPanel`/`FreightPanel`) owns `useLanes()`.
 */
export function LaneForm({
  lane,
  onChange,
  hazmat,
  onHazmatChange,
  savedLanes,
  onPickSavedLane,
  onSaveLane,
  isSaving = false,
  variant = 'parcel',
}: LaneFormProps) {
  const allErrors = validateLane(lane, undefined, variant)
  const { min, max } = shipDateWindow()
  // Errors still gate quoting (the owning panel calls validateLane itself), but a field's
  // message is only SHOWN once the field has a value or the user has left it, so an
  // untouched empty form doesn't greet the user (and screen readers) with alerts.
  const [touched, setTouched] = useState<Partial<Record<keyof LaneErrors, boolean>>>({})
  const dateValue = (variant === 'freight' ? lane.pickup_date : lane.ship_date) ?? ''
  const fieldValue: Record<keyof LaneErrors, string> = { from_zip: lane.from_zip, to_zip: lane.to_zip, ship_date: dateValue }
  const errors: LaneErrors = {}
  for (const key of Object.keys(allErrors) as (keyof LaneErrors)[]) {
    if (touched[key] || fieldValue[key] !== '') errors[key] = allErrors[key]
  }
  const touch = (key: keyof LaneErrors) => () => setTouched((t) => (t[key] ? t : { ...t, [key]: true }))
  const errId = (key: keyof LaneErrors) => (errors[key] ? `lane-form-${variant}-${key}-error` : undefined)
  const [savingName, setSavingName] = useState<string | null>(null)
  const isFreight = variant === 'freight'

  function patch(partial: Partial<LaneDraft>) {
    onChange({ ...lane, ...partial })
  }

  function toggleAccessorial(value: Accessorial, checked: boolean) {
    const current = lane.accessorials ?? []
    const next = checked ? [...current, value] : current.filter((a) => a !== value)
    patch({ accessorials: next })
  }

  function handlePickSaved(e: ChangeEvent<HTMLSelectElement>) {
    const id = e.target.value
    if (id === '') return
    const found = savedLanes.find((l) => l.id === id)
    if (found) onPickSavedLane(found)
  }

  function openSaveForm() {
    setSavingName('')
  }

  function confirmSave() {
    const name = (savingName ?? '').trim()
    if (name === '') return
    onSaveLane({
      name,
      from_zip: lane.from_zip,
      to_zip: lane.to_zip,
      residential: lane.residential ?? false,
      accessorials: isFreight ? (lane.accessorials ?? []) : [],
    })
    setSavingName(null)
  }

  return (
    <div className="lane-form" data-testid="lane-form">
      {savedLanes.length > 0 && (
        <div className="field">
          <label htmlFor="lane-form-saved">Saved lane</label>
          <select id="lane-form-saved" defaultValue="" onChange={handlePickSaved}>
            <option value="">Choose a saved lane…</option>
            {savedLanes.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="field">
        <label htmlFor="lane-form-from-zip">Ship from ZIP</label>
        <input
          id="lane-form-from-zip"
          type="text"
          value={lane.from_zip}
          onChange={(e) => patch({ from_zip: e.target.value })}
          aria-invalid={!!errors.from_zip}
          aria-describedby={errId('from_zip')}
          onBlur={touch('from_zip')}
        />
        {errors.from_zip && <p className="field-error" role="alert" id={errId('from_zip')}>{errors.from_zip}</p>}
      </div>

      <div className="field">
        <label htmlFor="lane-form-to-zip">Ship to ZIP</label>
        <input
          id="lane-form-to-zip"
          type="text"
          value={lane.to_zip}
          onChange={(e) => patch({ to_zip: e.target.value })}
          aria-invalid={!!errors.to_zip}
          aria-describedby={errId('to_zip')}
          onBlur={touch('to_zip')}
        />
        {errors.to_zip && <p className="field-error" role="alert" id={errId('to_zip')}>{errors.to_zip}</p>}
      </div>

      {!isFreight && (
        <label className="field-checkbox">
          <input type="checkbox" checked={lane.residential ?? false} onChange={(e) => patch({ residential: e.target.checked })} />
          Residential destination
        </label>
      )}

      {isFreight ? (
        <div className="field">
          <label htmlFor="lane-form-pickup-date">Pickup date</label>
          <input
            id="lane-form-pickup-date"
            type="date"
            min={min}
            max={max}
            value={lane.pickup_date ?? ''}
            onChange={(e) => patch({ pickup_date: e.target.value })}
            aria-invalid={!!errors.ship_date}
          aria-describedby={errId('ship_date')}
          onBlur={touch('ship_date')}
          />
          {errors.ship_date && <p className="field-error" role="alert" id={errId('ship_date')}>{errors.ship_date}</p>}
        </div>
      ) : (
        <div className="field">
          <label htmlFor="lane-form-ship-date">Ship date</label>
          <input
            id="lane-form-ship-date"
            type="date"
            min={min}
            max={max}
            value={lane.ship_date ?? ''}
            onChange={(e) => patch({ ship_date: e.target.value })}
            aria-invalid={!!errors.ship_date}
          aria-describedby={errId('ship_date')}
          onBlur={touch('ship_date')}
          />
          {errors.ship_date && <p className="field-error" role="alert" id={errId('ship_date')}>{errors.ship_date}</p>}
        </div>
      )}

      {isFreight && (
        <fieldset className="lane-form-accessorials">
          <legend>Accessorials</legend>
          {ACCESSORIAL_OPTIONS.map((opt) => (
            <label key={opt.value} className="field-checkbox">
              <input
                type="checkbox"
                checked={(lane.accessorials ?? []).includes(opt.value)}
                onChange={(e) => toggleAccessorial(opt.value, e.target.checked)}
              />
              {opt.label}
            </label>
          ))}
        </fieldset>
      )}

      <label className="field-checkbox">
        <input type="checkbox" checked={hazmat} onChange={(e) => onHazmatChange(e.target.checked)} />
        Hazmat contents
      </label>

      {savingName === null ? (
        <button type="button" onClick={openSaveForm}>
          Save lane
        </button>
      ) : (
        <div className="lane-form-save">
          <label htmlFor="lane-form-save-name">Lane name</label>
          <input id="lane-form-save-name" type="text" value={savingName} onChange={(e) => setSavingName(e.target.value)} />
          <button type="button" onClick={confirmSave} disabled={isSaving || savingName.trim() === ''}>
            Confirm save
          </button>
          <button type="button" onClick={() => setSavingName(null)}>
            Cancel
          </button>
        </div>
      )}
    </div>
  )
}
