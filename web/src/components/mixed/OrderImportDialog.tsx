import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMixedStore } from '../../state/mixedStore.ts'
import type { OrderRow as StoreOrderRow } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { formatInputLength, formatInputWeight } from '../../lib/units.ts'
import { duplicateColumnMessage, parseOrderText } from '../../lib/orderCsv.ts'
import type { ParsedRow, ParseOrderResult } from '../../lib/orderCsv.ts'

type ReplaceMode = 'replace' | 'append'

function newRowId(): string {
  return crypto.randomUUID()
}

/** One parsed CSV/paste row (`orderCsv.ts` shape) converted to a grid row (store shape),
 * for Replace/Append (spec §8 "Paste and import"). Canonical values are reformatted into
 * the current unit system for display; a cell that failed to parse (`null`) keeps its
 * original pasted text (via `parsed.raw`) so the user can see and fix exactly what they typed. */
function csvRowToStoreRow(parsed: ParsedRow, unitSystem: UnitSystem): StoreOrderRow {
  return {
    id: newRowId(),
    sku_id: parsed.sku,
    name: parsed.name,
    length: { raw: parsed.lengthMm !== null ? formatInputLength(parsed.lengthMm, unitSystem) : parsed.raw.length, value: parsed.lengthMm },
    width: { raw: parsed.widthMm !== null ? formatInputLength(parsed.widthMm, unitSystem) : parsed.raw.width, value: parsed.widthMm },
    height: { raw: parsed.heightMm !== null ? formatInputLength(parsed.heightMm, unitSystem) : parsed.raw.height, value: parsed.heightMm },
    weight: { raw: parsed.weightKg !== null ? formatInputWeight(parsed.weightKg, unitSystem) : parsed.raw.weight, value: parsed.weightKg },
    qty: { raw: parsed.qty !== null ? String(parsed.qty) : parsed.raw.qty, value: parsed.qty },
    allowed_upright: parsed.allowedUpright,
    max_load_on_top: {
      raw: parsed.maxLoadOnTopKg !== null ? formatInputWeight(parsed.maxLoadOnTopKg, unitSystem) : parsed.raw.maxWeightOnTop,
      value: parsed.maxLoadOnTopKg,
    },
    top_only: parsed.topOnly,
  }
}

function bareUnitsBannerText(unitSystem: UnitSystem): string {
  return unitSystem === 'imperial'
    ? 'No units in the header — read as inches and pounds. Add _mm / _in and _kg / _lb to be explicit.'
    : 'No units in the header — read as millimetres and kilograms. Add _mm / _in and _kg / _lb to be explicit.'
}

/** Renders one `CellError` per R3 (controller ruling): a row-count-mismatch error
 * (`column: 'row'`) reads "Row N: <message>"; any other cell error reads "Row N <Column>: <message>". */
function cellErrorText(error: ParseOrderResult['errors'][number]): string {
  return error.column === 'row' ? `Row ${error.row}: ${error.message}` : `Row ${error.row} ${error.column}: ${error.message}`
}

/**
 * Paste/import dialog (task W3, spec §8 "Paste and import"): a paste textarea and a file
 * input both feed the same pure `parseOrderText` (W2), showing unknown-column/bare-units/
 * missing-column feedback live as the text changes. Replace on a non-empty grid asks an
 * in-dialog confirm sentence (P-I4); Append never needs one. Focus trap mirrors
 * `MyCasesDialog.tsx`; returning focus to the opener is the parent's job (`OrderGrid.tsx`'s
 * `closeImport`), exactly like `CaseActions.tsx`'s `closeMyCases` does for that dialog.
 */
export function OrderImportDialog({ onClose }: { onClose: () => void }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const currentRows = useMixedStore((s) => s.rows)
  const setRows = useMixedStore((s) => s.setRows)

  const [text, setText] = useState('')
  const [mode, setMode] = useState<ReplaceMode>('replace')
  const [confirming, setConfirming] = useState(false)
  const dialogRef = useRef<HTMLDivElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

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

  const result = parseOrderText(text, { unitSystem })
  const ready = text.trim() !== '' && result.missingColumns.length === 0 && result.rows.length > 0

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => setText(String(reader.result ?? ''))
    reader.readAsText(file)
  }

  function applyRows(parsedRows: ParsedRow[]) {
    const imported = parsedRows.map((r) => csvRowToStoreRow(r, unitSystem))
    if (mode === 'append') {
      setRows([...currentRows, ...imported])
    } else {
      setRows(imported)
    }
    setConfirming(false)
    onClose()
  }

  function handleImportClick() {
    if (!ready) return
    if (mode === 'replace' && currentRows.length > 0) {
      setConfirming(true)
      return
    }
    applyRows(result.rows)
  }

  return (
    <div className="dialog-backdrop">
      <div role="dialog" aria-modal="true" aria-label="Paste and import rows" ref={dialogRef} tabIndex={-1} className="order-import-dialog">
        <div className="order-import-dialog-header">
          <h2>Paste and import rows</h2>
          <button type="button" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="field">
          <label htmlFor="order-import-textarea">Paste rows</label>
          <textarea id="order-import-textarea" value={text} onChange={(e) => setText(e.target.value)} rows={8} />
        </div>

        <div className="field">
          <label htmlFor="order-import-file">Import CSV file</label>
          <input id="order-import-file" type="file" accept=".csv,text/csv" ref={fileInputRef} onChange={handleFileChange} />
        </div>

        <div role="radiogroup" aria-label="Replace or append">
          <label>
            <input type="radio" name="order-import-mode" checked={mode === 'replace'} onChange={() => setMode('replace')} />
            Replace the existing rows
          </label>
          <label>
            <input type="radio" name="order-import-mode" checked={mode === 'append'} onChange={() => setMode('append')} />
            Append to the existing rows
          </label>
        </div>

        {result.unknownColumns.length > 0 && (
          <p className="order-import-note">Unknown columns (ignored): {result.unknownColumns.join(', ')}</p>
        )}
        {result.bareUnits && <p role="status" className="order-import-banner">{bareUnitsBannerText(unitSystem)}</p>}
        {result.missingColumns.length > 0 && (
          <p role="alert">Missing required column(s): {result.missingColumns.join(', ')}. Add them and try again.</p>
        )}
        {result.duplicateColumns.length > 0 && (
          <p role="alert">{result.duplicateColumns.map((name) => duplicateColumnMessage(name)).join(' ')}</p>
        )}
        {result.errors.length > 0 && (
          <ul aria-label="Row errors">
            {result.errors.map((err, i) => (
              <li key={i}>{cellErrorText(err)}</li>
            ))}
          </ul>
        )}

        {!confirming && (
          <div className="order-import-dialog-actions">
            <button type="button" onClick={handleImportClick} disabled={!ready}>
              Import
            </button>
            <button type="button" onClick={onClose}>
              Cancel
            </button>
          </div>
        )}

        {confirming && (
          <div role="alert" className="order-import-confirm">
            <p>
              Replace {currentRows.length} existing rows with {result.rows.length} rows from this file?
            </p>
            <button type="button" onClick={() => applyRows(result.rows)}>
              Confirm
            </button>
            <button type="button" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
