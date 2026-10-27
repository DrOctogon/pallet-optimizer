import { useLayoutEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMixedStore } from '../../state/mixedStore.ts'
import type { OrderRow as StoreOrderRow } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'
import type { UnitSystem, Upright } from '../../lib/schema.ts'
import { formatInputLength, formatInputWeight, parseLength, parseWeight } from '../../lib/units.ts'
import { parseMaxLoadOnTop } from '../../lib/maxOnTop.ts'
import { templateCsv, writeOrderCsv } from '../../lib/orderCsv.ts'
import type { OrderRow as CsvOrderRow } from '../../lib/orderCsv.ts'
import { OrderImportDialog } from './OrderImportDialog.tsx'
import { OrderTotals } from './OrderTotals.tsx'

// Mirrors `mixedStore.ts`'s own (unexported) `MAX_ROWS`; kept in sync by hand rather than
// exported from the store, so this file never edits `mixedStore.ts` (not this task's job
// per the brief — W1 owns that file; W3 only *uses* it).
const MAX_ROWS = 150

const MAX_LOAD_ON_TOP_TOOLTIP =
  "The heaviest total weight this SKU's cases can safely carry stacked above them. Leave blank if there is no limit."

type NumericFieldKey = 'length' | 'width' | 'height' | 'weight' | 'max_load_on_top'

const LENGTH_FIELDS = new Set<NumericFieldKey>(['length', 'width', 'height'])

const FIELD_LABELS: Record<NumericFieldKey | 'qty', string> = {
  length: 'Length',
  width: 'Width',
  height: 'Height',
  weight: 'Weight',
  qty: 'Qty',
  max_load_on_top: 'Max weight on top',
}

function lengthUnitLabel(u: UnitSystem): string {
  return u === 'imperial' ? 'in' : 'mm'
}

function weightUnitLabel(u: UnitSystem): string {
  return u === 'imperial' ? 'lb' : 'kg'
}

/** A numeric cell's blur-time parse/validate result: a failing cell carries its row-labelled
 * message (spec §8: "the row number and column in the message"), a passing one its canonical value. */
function validateNumericField(field: NumericFieldKey, raw: string, unitSystem: UnitSystem, rowIndex: number): { value: number | null; error: string | null } {
  const label = `Row ${rowIndex + 1} ${FIELD_LABELS[field]}`
  const trimmed = raw.trim()

  if (field === 'max_load_on_top') {
    // R14: this field's own parser, distinct from `parseWeight` — 0 is a valid, meaningful
    // value ("nothing may be stacked on this SKU") and must never be rejected or coerced to
    // null ("no limit"). Only blank is null; negative/non-numeric is the only error case.
    const result = parseMaxLoadOnTop(trimmed, unitSystem)
    if (result === 'invalid') return { value: null, error: `${label}: Enter 0 or more, or leave blank for no limit` }
    return { value: result, error: null }
  }

  if (LENGTH_FIELDS.has(field)) {
    if (trimmed === '') return { value: null, error: `${label}: This field is required` }
    const mm = parseLength(trimmed, unitSystem)
    if (mm === null) return { value: null, error: `${label}: Enter a positive number` }
    if (mm < 1 || mm > 20000) return { value: null, error: `${label}: Must be between 1 and 20,000 mm` }
    return { value: mm, error: null }
  }

  // field === 'weight'
  if (trimmed === '') return { value: null, error: `${label}: This field is required` }
  const kg = parseWeight(trimmed, unitSystem)
  if (kg === null) return { value: null, error: `${label}: Enter a positive number` }
  if (kg > 10000) return { value: null, error: `${label}: Must be at most 10,000 kg` }
  return { value: kg, error: null }
}

function validateQty(raw: string, rowIndex: number): { value: number | null; error: string | null } {
  const label = `Row ${rowIndex + 1} Qty`
  const trimmed = raw.trim()
  if (trimmed === '') return { value: null, error: `${label}: This field is required` }
  if (!/^\d+$/.test(trimmed)) return { value: null, error: `${label}: Use a whole number like 48` }
  const n = Number(trimmed)
  if (n < 1 || n > 20000) return { value: null, error: `${label}: Must be between 1 and 20,000` }
  return { value: n, error: null }
}

const SKU_RE = /^[A-Za-z0-9 ._/-]{1,40}$/

function validateSku(raw: string, rowIndex: number): string | null {
  const label = `Row ${rowIndex + 1} SKU`
  const trimmed = raw.trim()
  if (trimmed === '') return `${label}: SKU is required`
  if (!SKU_RE.test(trimmed)) return `${label}: SKU must be 1-40 characters using letters, numbers, spaces, or . _ / -`
  return null
}

function validateName(raw: string, rowIndex: number): string | null {
  if (raw.length > 80) return `Row ${rowIndex + 1} Name: Name must be 80 characters or fewer`
  return null
}

function fieldErrorKey(rowId: string, field: string): string {
  return `row:${rowId}:${field}`
}

function formatNumeric(field: NumericFieldKey, value: number, unitSystem: UnitSystem): string {
  return LENGTH_FIELDS.has(field) ? formatInputLength(value, unitSystem) : formatInputWeight(value, unitSystem)
}

function orientationSelectValue(upright: Upright[]): 'this' | 'any' | 'custom' {
  const set = new Set(upright)
  if (set.size === 1 && set.has('H')) return 'this'
  if (set.size === 3) return 'any'
  return 'custom'
}

const UPRIGHT_OPTIONS: { value: Upright; label: string }[] = [
  { value: 'H', label: 'Height vertical' },
  { value: 'W', label: 'Width vertical' },
  { value: 'L', label: 'Length vertical' },
]

/** Converts a grid row (store shape) to `orderCsv.ts`'s own row shape for `writeOrderCsv`
 * (Export CSV). Exported so `OrderImportDialog.tsx` can share it in the opposite direction
 * conceptually (it defines its own `csvRowToStoreRow`, kept there since import is its job). */
export function storeRowToCsvRow(row: StoreOrderRow): CsvOrderRow {
  return {
    sku: row.sku_id,
    name: row.name,
    lengthMm: row.length.value,
    widthMm: row.width.value,
    heightMm: row.height.value,
    weightKg: row.weight.value,
    qty: row.qty.value,
    allowedUpright: row.allowed_upright,
    maxLoadOnTopKg: row.max_load_on_top.value,
    topOnly: row.top_only,
  }
}

function downloadText(filename: string, text: string) {
  const blob = new Blob([text], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

/**
 * Order grid (task W3, spec §8 "Order grid"): a real `<table>`, one labelled input per
 * cell, add/delete/duplicate row actions, the 150-row cap, and blur-only validation (P-I8:
 * "validate on blur, one throttled live region"). Field errors live in
 * `useMixedStore.fieldErrors` under `row:<rowId>:<field>` keys, written only from each
 * cell's `onBlur` handler — since nothing else ever touches those keys, the live region
 * derived from them naturally updates "at most once per blur" without extra bookkeeping.
 */
export function OrderGrid() {
  const rows = useMixedStore((s) => s.rows)
  const addRow = useMixedStore((s) => s.addRow)
  const removeRow = useMixedStore((s) => s.removeRow)
  const duplicateRow = useMixedStore((s) => s.duplicateRow)
  const updateRow = useMixedStore((s) => s.updateRow)
  const setFieldError = useMixedStore((s) => s.setFieldError)
  const fieldErrors = useMixedStore((s) => s.fieldErrors)
  // R19 (W6-F1): a shared mixed view is read-only like `InputPanel`/`CaseInputPanel` — every
  // cell disabled and no Add/Paste/Import/per-row Duplicate/Delete action; "Duplicate" (the
  // TopBar project action, already wired) is the only way to edit it. Read straight from the
  // store, same convention as `PalletPicker.tsx`'s own `readOnly` read (no prop needed; this
  // component already reads every other field directly from `useMixedStore`).
  const readOnly = useMixedStore((s) => s.readOnly)
  const unitSystem = useAppStore((s) => s.unitSystem)
  // R27.1 (units bug): `displayUnit` is the unit every row's `raw` text was last formatted
  // for, which can start (or stay) out of sync with the app's live `unitSystem` — e.g. the
  // user toggles Metric in Pallet mode, then switches to Mixed mode for the first time; the
  // store's rows were formatted at creation time for whatever unit was current *then*, not
  // "now". `useLayoutEffect` (not `useEffect`) so the correction lands before paint, with no
  // visible flash of the wrong unit's values; re-fires on every live toggle too, since both
  // read from the same two values.
  const displayUnit = useMixedStore((s) => s.displayUnit)
  const reformatForUnit = useMixedStore((s) => s.reformatForUnit)

  const [customOpenIds, setCustomOpenIds] = useState<Set<string>>(new Set())
  const [importOpen, setImportOpen] = useState(false)
  const pasteButtonRef = useRef<HTMLButtonElement>(null)
  const importButtonRef = useRef<HTMLButtonElement>(null)
  const openerRef = useRef<HTMLButtonElement | null>(null)

  const atCap = rows.length >= MAX_ROWS
  const rowCountId = 'order-grid-row-count'

  useLayoutEffect(() => {
    if (displayUnit !== unitSystem) reformatForUnit(unitSystem)
  }, [displayUnit, unitSystem, reformatForUnit])

  function closeImport() {
    setImportOpen(false)
    openerRef.current?.focus()
  }

  function openImportFrom(button: HTMLButtonElement | null) {
    openerRef.current = button
    setImportOpen(true)
  }

  function handleNumericChange(row: StoreOrderRow, field: NumericFieldKey, raw: string) {
    // Live value only (no error announced) — error is silently re-evaluated so the fields
    // that *do* feed `OrderTotals` stay responsive; `errors` never surface until blur (P-I8).
    const result = validateNumericField(field, raw, unitSystem, 0)
    updateRow(row.id, { [field]: { raw, value: result.value } } as Partial<StoreOrderRow>)
  }

  function handleNumericBlur(rowId: string, field: NumericFieldKey, raw: string, rowIndex: number) {
    const result = validateNumericField(field, raw, unitSystem, rowIndex)
    setFieldError(fieldErrorKey(rowId, field), result.error)
    const nextRaw = result.error ? raw : result.value !== null ? formatNumeric(field, result.value, unitSystem) : ''
    updateRow(rowId, { [field]: { raw: nextRaw, value: result.value } } as Partial<StoreOrderRow>)
  }

  function handleQtyChange(row: StoreOrderRow, raw: string) {
    const result = validateQty(raw, 0)
    updateRow(row.id, { qty: { raw, value: result.value } })
  }

  function handleQtyBlur(rowId: string, raw: string, rowIndex: number) {
    const result = validateQty(raw, rowIndex)
    setFieldError(fieldErrorKey(rowId, 'qty'), result.error)
    const nextRaw = result.error ? raw : result.value !== null ? String(result.value) : ''
    updateRow(rowId, { qty: { raw: nextRaw, value: result.value } })
  }

  function handleSkuBlur(rowId: string, raw: string, rowIndex: number) {
    const error = validateSku(raw, rowIndex)
    setFieldError(fieldErrorKey(rowId, 'sku_id'), error)
    updateRow(rowId, { sku_id: raw.trim() })
  }

  function handleNameBlur(rowId: string, raw: string, rowIndex: number) {
    const error = validateName(raw, rowIndex)
    setFieldError(fieldErrorKey(rowId, 'name'), error)
  }

  function handleOrientationSelect(row: StoreOrderRow, value: string) {
    if (value === 'this') {
      updateRow(row.id, { allowed_upright: ['H'] })
      setCustomOpenIds((prev) => {
        const next = new Set(prev)
        next.delete(row.id)
        return next
      })
      return
    }
    if (value === 'any') {
      updateRow(row.id, { allowed_upright: ['H', 'W', 'L'] })
      setCustomOpenIds((prev) => {
        const next = new Set(prev)
        next.delete(row.id)
        return next
      })
      return
    }
    // 'custom': open the checkboxes without changing the row's current selection.
    setCustomOpenIds((prev) => new Set(prev).add(row.id))
  }

  function toggleUpright(row: StoreOrderRow, value: Upright) {
    const current = row.allowed_upright
    if (current.includes(value)) {
      if (current.length <= 1) return // never drop to zero (uprightListSchema requires >=1)
      updateRow(row.id, { allowed_upright: current.filter((u) => u !== value) })
      return
    }
    updateRow(row.id, { allowed_upright: [...current, value] })
  }

  function errorRowIds(): string[] {
    const ids = new Set<string>()
    for (const row of rows) {
      const hasError = Object.keys(fieldErrors).some((k) => k.startsWith(`row:${row.id}:`) && fieldErrors[k])
      if (hasError) ids.add(row.id)
    }
    return rows.filter((r) => ids.has(r.id)).map((r) => r.id)
  }

  function goToFirstError() {
    const [firstId] = errorRowIds()
    if (!firstId) return
    const errorKey = Object.keys(fieldErrors).find((k) => k.startsWith(`row:${firstId}:`) && fieldErrors[k])
    if (!errorKey) return
    const field = errorKey.split(':')[2]
    document.getElementById(`mixed-row-${firstId}-${field}`)?.focus()
  }

  function handleDownloadTemplate() {
    downloadText('mixed-pallet-order-template.csv', templateCsv(unitSystem))
  }

  function handleExportCsv() {
    const csvRows = rows.map(storeRowToCsvRow)
    downloadText('mixed-pallet-order.csv', writeOrderCsv(csvRows, unitSystem))
  }

  const errorCount = errorRowIds().length

  return (
    <div className="order-grid-panel" data-testid="order-grid-panel">
      <p role="status" aria-live="polite" className="order-grid-live-region">
        {/* R37a (controller finding): "0 rows have errors" was permanent noise on every
            clean order — only announce a count once there IS one, singular at exactly 1.
            The <p> itself stays mounted unconditionally (same "live region present,
            conditionally empty" convention as `mixed-stale-notice`/`mixed-viewer3d-hover`:
            assistive tech always has a status landmark to poll, and a conditionally
            mounted/unmounted line would change this row's height on every error<->clean
            transition). */}
        {errorCount > 0 && (
          <>
            {errorCount} row{errorCount === 1 ? '' : 's'} {errorCount === 1 ? 'has' : 'have'} errors
            <button type="button" onClick={goToFirstError}>
              Go to first
            </button>
          </>
        )}
      </p>

      <div className="order-grid-scroll">
        <table className="order-grid-table">
          <thead>
            <tr>
              <th>SKU</th>
              <th>Name</th>
              <th>Length</th>
              <th>Width</th>
              <th>Height</th>
              <th>Weight</th>
              <th>Qty</th>
              <th>Orientation</th>
              <th title={MAX_LOAD_ON_TOP_TOOLTIP}>Max weight on top</th>
              <th>Top only</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => {
              const n = index + 1
              const selectValue = customOpenIds.has(row.id) ? 'custom' : orientationSelectValue(row.allowed_upright)
              return (
                <tr key={row.id}>
                  <td>
                    <input
                      id={`mixed-row-${row.id}-sku_id`}
                      type="text"
                      aria-label={`Row ${n} SKU`}
                      aria-invalid={fieldErrors[fieldErrorKey(row.id, 'sku_id')] ? true : undefined}
                      aria-describedby={fieldErrors[fieldErrorKey(row.id, 'sku_id')] ? `mixed-row-${row.id}-sku_id-error` : undefined}
                      value={row.sku_id}
                      disabled={readOnly}
                      onChange={(e: ChangeEvent<HTMLInputElement>) => updateRow(row.id, { sku_id: e.target.value })}
                      onBlur={(e) => handleSkuBlur(row.id, e.target.value, index)}
                    />
                    {fieldErrors[fieldErrorKey(row.id, 'sku_id')] && (
                      <p role="alert" id={`mixed-row-${row.id}-sku_id-error`}>
                        {fieldErrors[fieldErrorKey(row.id, 'sku_id')]}
                      </p>
                    )}
                  </td>
                  <td>
                    <input
                      id={`mixed-row-${row.id}-name`}
                      type="text"
                      aria-label={`Row ${n} Name`}
                      aria-describedby={fieldErrors[fieldErrorKey(row.id, 'name')] ? `mixed-row-${row.id}-name-error` : undefined}
                      value={row.name}
                      disabled={readOnly}
                      onChange={(e: ChangeEvent<HTMLInputElement>) => updateRow(row.id, { name: e.target.value })}
                      onBlur={(e) => handleNameBlur(row.id, e.target.value, index)}
                    />
                    {fieldErrors[fieldErrorKey(row.id, 'name')] && (
                      <p role="alert" id={`mixed-row-${row.id}-name-error`}>
                        {fieldErrors[fieldErrorKey(row.id, 'name')]}
                      </p>
                    )}
                  </td>
                  {(['length', 'width', 'height', 'weight'] as NumericFieldKey[]).map((field) => {
                    const cell = row[field]
                    const unitLabel = LENGTH_FIELDS.has(field) ? lengthUnitLabel(unitSystem) : weightUnitLabel(unitSystem)
                    const errKey = fieldErrorKey(row.id, field)
                    return (
                      <td key={field}>
                        <input
                          id={`mixed-row-${row.id}-${field}`}
                          type="text"
                          inputMode="decimal"
                          aria-label={`Row ${n} ${FIELD_LABELS[field]} (${unitLabel})`}
                          aria-invalid={fieldErrors[errKey] ? true : undefined}
                          aria-describedby={fieldErrors[errKey] ? `mixed-row-${row.id}-${field}-error` : undefined}
                          value={cell.raw}
                          disabled={readOnly}
                          onChange={(e: ChangeEvent<HTMLInputElement>) => handleNumericChange(row, field, e.target.value)}
                          onBlur={(e) => handleNumericBlur(row.id, field, e.target.value, index)}
                        />
                        {fieldErrors[errKey] && (
                          <p role="alert" id={`mixed-row-${row.id}-${field}-error`}>
                            {fieldErrors[errKey]}
                          </p>
                        )}
                      </td>
                    )
                  })}
                  <td>
                    <input
                      id={`mixed-row-${row.id}-qty`}
                      type="text"
                      inputMode="numeric"
                      aria-label={`Row ${n} Qty`}
                      aria-invalid={fieldErrors[fieldErrorKey(row.id, 'qty')] ? true : undefined}
                      aria-describedby={fieldErrors[fieldErrorKey(row.id, 'qty')] ? `mixed-row-${row.id}-qty-error` : undefined}
                      value={row.qty.raw}
                      disabled={readOnly}
                      onChange={(e: ChangeEvent<HTMLInputElement>) => handleQtyChange(row, e.target.value)}
                      onBlur={(e) => handleQtyBlur(row.id, e.target.value, index)}
                    />
                    {fieldErrors[fieldErrorKey(row.id, 'qty')] && (
                      <p role="alert" id={`mixed-row-${row.id}-qty-error`}>
                        {fieldErrors[fieldErrorKey(row.id, 'qty')]}
                      </p>
                    )}
                  </td>
                  <td>
                    <select
                      aria-label={`Row ${n} Orientation`}
                      value={selectValue}
                      disabled={readOnly}
                      onChange={(e: ChangeEvent<HTMLSelectElement>) => handleOrientationSelect(row, e.target.value)}
                    >
                      <option value="this">This side up</option>
                      <option value="any">Any side up</option>
                      <option value="custom">Custom…</option>
                    </select>
                    {selectValue === 'custom' && (
                      <div className="order-grid-upright-checkboxes">
                        {UPRIGHT_OPTIONS.map((o) => (
                          <label key={o.value} htmlFor={`mixed-row-${row.id}-upright-${o.value}`}>
                            <input
                              id={`mixed-row-${row.id}-upright-${o.value}`}
                              type="checkbox"
                              aria-label={`Row ${n} ${o.label}`}
                              checked={row.allowed_upright.includes(o.value)}
                              disabled={readOnly}
                              onChange={() => toggleUpright(row, o.value)}
                            />
                            {o.label}
                          </label>
                        ))}
                      </div>
                    )}
                  </td>
                  <td>
                    <input
                      id={`mixed-row-${row.id}-max_load_on_top`}
                      type="text"
                      inputMode="decimal"
                      aria-label={`Row ${n} Max weight on top (${weightUnitLabel(unitSystem)})`}
                      aria-invalid={fieldErrors[fieldErrorKey(row.id, 'max_load_on_top')] ? true : undefined}
                      aria-describedby={fieldErrors[fieldErrorKey(row.id, 'max_load_on_top')] ? `mixed-row-${row.id}-max_load_on_top-error` : undefined}
                      value={row.max_load_on_top.raw}
                      disabled={readOnly}
                      onChange={(e: ChangeEvent<HTMLInputElement>) => handleNumericChange(row, 'max_load_on_top', e.target.value)}
                      onBlur={(e) => handleNumericBlur(row.id, 'max_load_on_top', e.target.value, index)}
                    />
                    {fieldErrors[fieldErrorKey(row.id, 'max_load_on_top')] && (
                      <p role="alert" id={`mixed-row-${row.id}-max_load_on_top-error`}>
                        {fieldErrors[fieldErrorKey(row.id, 'max_load_on_top')]}
                      </p>
                    )}
                  </td>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Row ${n} Top only`}
                      checked={row.top_only}
                      disabled={readOnly}
                      onChange={() => updateRow(row.id, { top_only: !row.top_only })}
                    />
                  </td>
                  <td>
                    {!readOnly && (
                      <>
                        <button type="button" aria-label={`Duplicate row ${n}`} onClick={() => duplicateRow(row.id)} disabled={atCap}>
                          Duplicate
                        </button>
                        <button type="button" aria-label={`Delete row ${n}`} onClick={() => removeRow(row.id)}>
                          Delete
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <div className="order-grid-toolbar">
        {!readOnly && (
          <button type="button" onClick={addRow} disabled={atCap} aria-describedby={rowCountId}>
            Add row
          </button>
        )}
        <p id={rowCountId}>
          {rows.length} of {MAX_ROWS} SKUs
        </p>
        <OrderTotals rows={rows} unitSystem={unitSystem} />
        {/* R19 (W6-F1): hidden entirely when readOnly (no Paste action on a shared view), and
            hidden while the order is empty even when editable — `MixedSummary`'s own
            empty-state message already offers a "Paste rows" button there, and showing two
            buttons with the same label at once was the duplicate this ruling calls out. */}
        {!readOnly && rows.length > 0 && (
          <button type="button" ref={pasteButtonRef} onClick={() => openImportFrom(pasteButtonRef.current)}>
            Paste rows
          </button>
        )}
        {!readOnly && (
          <button type="button" ref={importButtonRef} onClick={() => openImportFrom(importButtonRef.current)}>
            Import CSV
          </button>
        )}
        <button type="button" onClick={handleDownloadTemplate}>
          Download template
        </button>
        <button type="button" onClick={handleExportCsv}>
          Export CSV
        </button>
      </div>

      {importOpen && <OrderImportDialog onClose={closeImport} />}
    </div>
  )
}
