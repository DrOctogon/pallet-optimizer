import { useState } from 'react'
import type { ChangeEvent } from 'react'
import type { LaneDraft } from '../../state/shippingStore.ts'
import type { SavedLane, SavedLaneIn } from '../../lib/shippingSchema.ts'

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
 * `today` is injectable for tests; defaults to the real clock. */
export function shipDateWindow(today: Date = new Date()): { min: string; max: string } {
  const max = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 30)
  return { min: isoDate(today), max: isoDate(max) }
}

export type LaneErrors = { from_zip?: string; to_zip?: string; ship_date?: string }

/** Validates a lane draft against spec §4.3's ZIP pattern and ship-date window. Returns an
 * empty object when everything is valid (so `Object.keys(validateLane(...)).length === 0`
 * is the "can quote" gate). */
export function validateLane(lane: LaneDraft, today: Date = new Date()): LaneErrors {
  const errors: LaneErrors = {}
  if (!ZIP_PATTERN.test(lane.from_zip)) errors.from_zip = 'Enter a 5-digit ZIP code (e.g. 93101)'
  if (!ZIP_PATTERN.test(lane.to_zip)) errors.to_zip = 'Enter a 5-digit ZIP code (e.g. 10001)'
  const { min, max } = shipDateWindow(today)
  const shipDate = lane.ship_date ?? null
  if (!shipDate) {
    errors.ship_date = 'Choose a ship date'
  } else if (shipDate < min || shipDate > max) {
    errors.ship_date = `Ship date must be between ${min} and ${max}`
  }
  return errors
}

export type LaneFormProps = {
  lane: LaneDraft
  onChange: (lane: LaneDraft) => void
  hazmat: boolean
  onHazmatChange: (hazmat: boolean) => void
  savedLanes: SavedLane[]
  onPickSavedLane: (lane: SavedLane) => void
  onSaveLane: (input: SavedLaneIn) => void
  isSaving?: boolean
}

/**
 * The parcel lane form (spec §1.2 "Quote this case", §1.5 "Saved lanes"): ship-from/ship-to
 * ZIP, residential destination, ship date (today..+30), "Hazmat contents", and a saved-lane
 * picker with "Save lane". A pure controlled component — no data fetching of its own — so it
 * can be unit tested without a TanStack Query provider; `ShippingPanel` owns `useLanes()`.
 */
export function LaneForm({ lane, onChange, hazmat, onHazmatChange, savedLanes, onPickSavedLane, onSaveLane, isSaving = false }: LaneFormProps) {
  const errors = validateLane(lane)
  const { min, max } = shipDateWindow()
  const [savingName, setSavingName] = useState<string | null>(null)

  function patch(partial: Partial<LaneDraft>) {
    onChange({ ...lane, ...partial })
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
    onSaveLane({ name, from_zip: lane.from_zip, to_zip: lane.to_zip, residential: lane.residential ?? false, accessorials: [] })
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
        />
        {errors.from_zip && <p className="field-error" role="alert">{errors.from_zip}</p>}
      </div>

      <div className="field">
        <label htmlFor="lane-form-to-zip">Ship to ZIP</label>
        <input
          id="lane-form-to-zip"
          type="text"
          value={lane.to_zip}
          onChange={(e) => patch({ to_zip: e.target.value })}
          aria-invalid={!!errors.to_zip}
        />
        {errors.to_zip && <p className="field-error" role="alert">{errors.to_zip}</p>}
      </div>

      <label className="field-checkbox">
        <input type="checkbox" checked={lane.residential ?? false} onChange={(e) => patch({ residential: e.target.checked })} />
        Residential destination
      </label>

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
        />
        {errors.ship_date && <p className="field-error" role="alert">{errors.ship_date}</p>}
      </div>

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
