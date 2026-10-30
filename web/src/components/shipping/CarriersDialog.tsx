import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useCarriers } from '../../lib/shippingApi.ts'
import { useShippingStore } from '../../state/shippingStore.ts'
import type { CarrierStatus } from '../../lib/shippingSchema.ts'
import { QuoteHistory } from './QuoteHistory.tsx'

type Tab = 'carriers' | 'history'

/** Known field labels (spec §1.1, §3.1, §9) — the wire only ever tells us which fields are
 * *already set* (`fields_set`) for a connected provider, never the full field list for one
 * that isn't connected yet, so the field set a provider's form offers is this static map,
 * keyed by `provider`, mirroring the API's own `quotes/types.py` `PROVIDERS` registry. */
const FIELD_LABELS: Record<string, string> = {
  api_key: 'API key',
  client_id: 'Client ID',
  client_secret: 'Client secret',
  account_number: 'Account number',
  freight_account_number: 'FedEx Freight account number (optional)',
}

const SECRET_FIELD_NAMES = new Set(['api_key', 'client_secret'])

const PROVIDER_FIELDS: Record<string, string[]> = {
  easypost: ['api_key'],
  usps: ['client_id', 'client_secret'],
  fedex: ['client_id', 'client_secret', 'account_number', 'freight_account_number'],
  loadsmart: ['client_id', 'client_secret'],
  fake: ['api_key'],
}

/** Falls back to whatever the row already reports as set (or a single `api_key` field) for
 * a provider this map doesn't know about yet, so a future provider never renders an empty
 * form instead of at least something editable. */
function fieldsForProvider(status: CarrierStatus): string[] {
  return PROVIDER_FIELDS[status.provider] ?? (status.fields_set.length > 0 ? status.fields_set : ['api_key'])
}

/** The four base states (spec §1.1) — gated-provider text is layered on top of this by the
 * caller, never folded into this string, so the two can be asserted independently. */
function baseStatusText(status: CarrierStatus): string {
  if (!status.connected) return 'Not connected'
  if (status.last_test && !status.last_test.ok) return `Error: ${status.last_test.message}`
  return status.environment === 'production' ? 'Connected · Production' : 'Connected · Test'
}

type CarrierRowProps = {
  status: CarrierStatus
  put: (provider: string, body: { environment: 'test' | 'production'; fields: Record<string, string> }) => Promise<CarrierStatus>
  remove: (provider: string) => Promise<void>
  test: (provider: string) => Promise<{ ok: boolean; message: string }>
}

/** One provider row (spec §1.1): status, hint, help text + sign-up link, and the
 * Connect/Edit/Test connection/Disconnect actions. Each row owns its own form/test/confirm
 * state so testing or editing one provider never disturbs another's. */
function CarrierRow({ status, put, remove, test }: CarrierRowProps) {
  const [formOpen, setFormOpen] = useState(false)
  const [environment, setEnvironment] = useState<'test' | 'production'>(status.environment ?? 'test')
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({})
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null)
  const [testing, setTesting] = useState(false)
  const [confirmingDisconnect, setConfirmingDisconnect] = useState(false)

  const fields = fieldsForProvider(status)
  const gateEntries = Object.entries(status.gates)
  const showGated = status.connected && gateEntries.length > 0

  function openForm() {
    setSaveError(null)
    setEnvironment(status.environment ?? 'test')
    setFieldValues({})
    setFormOpen(true)
  }

  function cancelForm() {
    setFormOpen(false)
    setFieldValues({})
    setSaveError(null)
  }

  function updateField(name: string, value: string) {
    setFieldValues((prev) => ({ ...prev, [name]: value }))
  }

  async function submitForm() {
    setSaveError(null)
    setSaving(true)
    try {
      // Only non-blank fields are sent: an untouched secret then keeps the stored value
      // (spec §1.1 "can't be read back"), and an untouched non-secret field is never
      // accidentally overwritten with an empty string either.
      const fieldsToSend = Object.fromEntries(Object.entries(fieldValues).filter(([, v]) => v !== ''))
      await put(status.provider, { environment, fields: fieldsToSend })
      // Secret inputs are cleared after save (spec §1.1) — closing the form unmounts
      // them, so no secret value is left sitting in the DOM.
      setFormOpen(false)
      setFieldValues({})
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  async function runTest() {
    setTesting(true)
    setTestResult(null)
    try {
      const result = await test(status.provider)
      setTestResult(result)
    } catch (e) {
      setTestResult({ ok: false, message: e instanceof Error ? e.message : 'Test failed' })
    } finally {
      setTesting(false)
    }
  }

  async function confirmDisconnect() {
    await remove(status.provider)
    setConfirmingDisconnect(false)
    setTestResult(null)
  }

  return (
    <li className="carrier-row">
      <div className="carrier-row-header">
        <span className="carrier-row-label">{status.label}</span>
        <span className="carrier-row-status">{baseStatusText(status)}</span>
        {status.hint && <span className="carrier-row-hint">{`••••${status.hint}`}</span>}
      </div>

      {showGated && (
        <div className="carrier-row-gated">
          <p>Saved — quotes coming soon</p>
          {gateEntries.map(([mode, reason]) => (
            <p key={mode}>{reason}</p>
          ))}
        </div>
      )}

      <p className="carrier-row-help">
        {status.help_text}{' '}
        <a href={status.signup_url} target="_blank" rel="noopener noreferrer">
          Sign up
        </a>
      </p>

      <div className="carrier-row-actions">
        <button type="button" onClick={formOpen ? cancelForm : openForm}>
          {status.connected ? 'Edit' : 'Connect'}
        </button>
        <button type="button" onClick={runTest} disabled={!status.connected || testing}>
          Test connection
        </button>
        {!confirmingDisconnect && (
          <button type="button" onClick={() => setConfirmingDisconnect(true)} disabled={!status.connected}>
            Disconnect
          </button>
        )}
        {confirmingDisconnect && (
          <>
            <span>Disconnect {status.label}?</span>
            <button type="button" onClick={confirmDisconnect}>
              Confirm disconnect
            </button>
            <button type="button" onClick={() => setConfirmingDisconnect(false)}>
              Cancel
            </button>
          </>
        )}
      </div>

      {testResult && <p role="status">{testResult.message}</p>}

      {formOpen && (
        <div className="carrier-row-form">
          {saveError && <p role="alert">{saveError}</p>}
          <fieldset>
            <legend>Environment</legend>
            <label>
              <input
                type="radio"
                name={`environment-${status.provider}`}
                checked={environment === 'test'}
                onChange={() => setEnvironment('test')}
              />
              Test
            </label>
            <label>
              <input
                type="radio"
                name={`environment-${status.provider}`}
                checked={environment === 'production'}
                onChange={() => setEnvironment('production')}
              />
              Production
            </label>
          </fieldset>
          {fields.map((name) => {
            const isSecret = SECRET_FIELD_NAMES.has(name)
            const label = FIELD_LABELS[name] ?? name
            const inputId = `carrier-${status.provider}-${name}`
            return (
              <div className="field" key={name}>
                <label htmlFor={inputId}>{label}</label>
                <input
                  id={inputId}
                  type={isSecret ? 'password' : 'text'}
                  autoComplete="off"
                  value={fieldValues[name] ?? ''}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => updateField(name, e.target.value)}
                />
                {isSecret && status.fields_set.includes(name) && <p className="field-hint">Leave blank to keep the saved value.</p>}
              </div>
            )
          })}
          <button type="button" onClick={submitForm} disabled={saving}>
            Save
          </button>
          <button type="button" onClick={cancelForm}>
            Cancel
          </button>
        </div>
      )}
    </li>
  )
}

/**
 * Carriers dialog (spec §1.1, §1.5): mounted once at the app root and gated entirely on
 * `useShippingStore().carriersOpen` — the TopBar buttons just call `setCarriersOpen(true)`,
 * so there's exactly one mount point rather than one dialog instance per tool. Reuses
 * `ProjectsDialog`/`MyCasesDialog`'s `role="dialog"` + focus-trap + Escape pattern. Two
 * tabs: Carriers (connect/edit/test/disconnect) and History (`QuoteHistory`).
 */
export function CarriersDialog() {
  const open = useShippingStore((s) => s.carriersOpen)
  const setOpen = useShippingStore((s) => s.setCarriersOpen)
  const [tab, setTab] = useState<Tab>('carriers')
  const { data, isLoading, error, put, remove, test } = useCarriers()
  const dialogRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (open) dialogRef.current?.focus()
  }, [open])

  useEffect(() => {
    if (!open) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setOpen(false)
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
  }, [open, setOpen])

  if (!open) return null

  return (
    <div className="dialog-backdrop">
      <div role="dialog" aria-modal="true" aria-label="Carriers" ref={dialogRef} tabIndex={-1} className="carriers-dialog">
        <div className="carriers-dialog-header">
          <h2>Carriers</h2>
          <button type="button" aria-label="Close" onClick={() => setOpen(false)}>
            ×
          </button>
        </div>

        <div className="carriers-dialog-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={tab === 'carriers'} onClick={() => setTab('carriers')}>
            Carriers
          </button>
          <button type="button" role="tab" aria-selected={tab === 'history'} onClick={() => setTab('history')}>
            History
          </button>
        </div>

        {tab === 'carriers' && (
          <div role="tabpanel">
            {error && <p role="alert">{error.message}</p>}
            {!error && isLoading && <p>Loading…</p>}
            {data && (
              <ul className="carriers-list">
                {data.map((status) => (
                  <CarrierRow key={status.provider} status={status} put={put} remove={remove} test={test} />
                ))}
              </ul>
            )}
          </div>
        )}

        {tab === 'history' && (
          <div role="tabpanel">
            <QuoteHistory />
          </div>
        )}
      </div>
    </div>
  )
}
