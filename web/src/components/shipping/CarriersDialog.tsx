import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, KeyboardEvent as ReactKeyboardEvent } from 'react'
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

const TABS: Tab[] = ['carriers', 'history']
const TAB_LABEL: Record<Tab, string> = { carriers: 'Carriers', history: 'History' }

function tabId(t: Tab): string {
  return `carriers-dialog-tab-${t}`
}
function panelId(t: Tab): string {
  return `carriers-dialog-panel-${t}`
}

/**
 * The Carriers dialog's actual content (spec §1.1, §1.5): status/connect/edit/test/
 * disconnect per provider, plus the History tab (`QuoteHistory`). Split out from
 * `CarriersDialog` (R27, W2-C1) so it only exists in the React tree — and so its
 * `useCarriers()` mutation observer only exists — while the dialog is open: the parent
 * mounts this component on open and unmounts it on close (Escape, the × button or the
 * backdrop all just flip the store flag, which the parent turns into a mount/unmount).
 * Before this split, `CarriersDialog` called `useCarriers()` unconditionally and only
 * hid its JSX behind `if (!open) return null` — the component itself, and the credential
 * PUT mutation's observer, kept running for the rest of the session, so the mutation's
 * `gcTime: 0` (R23) never actually got to fire: `Mutation.removeObserver` (which schedules
 * the GC timeout) only runs once a mutation has no observer left, and the hook itself was
 * always exactly one. A real unmount here is what finally gives it one.
 */
function CarriersDialogBody({ onClose }: { onClose: () => void }) {
  const [tab, setTab] = useState<Tab>('carriers')
  const { data, isLoading, error, put, remove, test } = useCarriers()
  const dialogRef = useRef<HTMLDivElement>(null)
  const tabRefs = useRef<Partial<Record<Tab, HTMLButtonElement | null>>>({})
  // Spec M2 / W2-I2: focus returns to whatever had it right before this body mounted —
  // the button that opened the dialog, since opening always happens via a click that
  // still holds focus at the moment `open` flips true and this component mounts. Every
  // close path (Escape, ×, backdrop) unmounts this component via the same `onClose` ->
  // store flip -> parent stops rendering it, so one cleanup here covers all three.
  const openerRef = useRef<Element | null>(null)

  useEffect(() => {
    openerRef.current = document.activeElement
    dialogRef.current?.focus()
    return () => {
      const opener = openerRef.current
      if (opener instanceof HTMLElement && document.body.contains(opener)) opener.focus()
    }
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

  /** Roving tabindex + Left/Right/Home/End (spec R28, W2-I2): the tablist follows the
   * WAI-ARIA tabs pattern — only the active tab is in the Tab sequence (`tabIndex 0`),
   * the others are `-1` and reachable with the arrow keys instead, matching the real
   * keyboard affordance a `role="tab"` promises a screen-reader user. */
  function onTablistKeyDown(e: ReactKeyboardEvent<HTMLDivElement>) {
    const idx = TABS.indexOf(tab)
    let nextIdx: number | null = null
    if (e.key === 'ArrowRight') nextIdx = (idx + 1) % TABS.length
    else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + TABS.length) % TABS.length
    else if (e.key === 'Home') nextIdx = 0
    else if (e.key === 'End') nextIdx = TABS.length - 1
    if (nextIdx === null) return
    e.preventDefault()
    const next = TABS[nextIdx]!
    setTab(next)
    tabRefs.current[next]?.focus()
  }

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Carriers"
        ref={dialogRef}
        tabIndex={-1}
        className="carriers-dialog"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="carriers-dialog-header">
          <h2>Carriers</h2>
          <button type="button" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="carriers-dialog-tabs" role="tablist" aria-label="Carriers dialog sections" onKeyDown={onTablistKeyDown}>
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              role="tab"
              id={tabId(t)}
              aria-selected={tab === t}
              aria-controls={panelId(t)}
              tabIndex={tab === t ? 0 : -1}
              ref={(el) => {
                tabRefs.current[t] = el
              }}
              onClick={() => setTab(t)}
            >
              {TAB_LABEL[t]}
            </button>
          ))}
        </div>

        {tab === 'carriers' && (
          <div role="tabpanel" id={panelId('carriers')} aria-labelledby={tabId('carriers')}>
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
          <div role="tabpanel" id={panelId('history')} aria-labelledby={tabId('history')}>
            <QuoteHistory />
          </div>
        )}
      </div>
    </div>
  )
}

/**
 * Carriers dialog shell (spec §1.1, §1.5): mounted once at the app root, gated entirely on
 * `useShippingStore().carriersOpen` — the TopBar buttons just call `setCarriersOpen(true)`.
 * This component itself calls no hook besides the one store read (R27, W2-C1): it renders
 * `null` when closed and `CarriersDialogBody` when open, so the body — and every hook it
 * owns, including `useCarriers()`'s credential-PUT mutation — genuinely mounts/unmounts
 * with the dialog instead of running for the whole SPA session behind a hidden `null` JSX
 * return. That real unmount is what lets `gcTime: 0` (R23) actually evict the mutation's
 * secret-carrying `variables` on close, not just in theory.
 */
export function CarriersDialog() {
  const open = useShippingStore((s) => s.carriersOpen)
  const setOpen = useShippingStore((s) => s.setCarriersOpen)
  if (!open) return null
  return <CarriersDialogBody onClose={() => setOpen(false)} />
}
