import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { CarriersDialog } from './CarriersDialog.tsx'
import { useShippingStore } from '../../state/shippingStore.ts'
import { CARRIERS_LIST } from '../../test/shippingFixtures.ts'
import type { CarrierStatus, HistorySummary } from '../../lib/shippingSchema.ts'
import App from '../../App.tsx'
import { useAppStore } from '../../state/store.ts'
import { makeResult } from '../../test/factories.ts'
import * as api from '../../lib/api.ts'

vi.mock('../../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

const HINT_FIELD: Record<string, string> = { easypost: 'api_key', usps: 'client_secret', fedex: 'client_secret', loadsmart: 'client_secret', fake: 'api_key' }

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return { ok: status >= 200 && status < 300, status, statusText: 'Error', json: async () => body }
}

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

/** A tiny fake server: GET/PUT/DELETE `/api/carriers...`, POST `.../test`, and the history
 * endpoints, backed by a mutable in-memory list/history so PUT/DELETE/test and Clear history
 * are visible on the *next* GET (via TanStack Query's invalidate-on-success) the same way the
 * real API would behave — not just asserting the request was sent. */
function installFakeServer(initialCarriers: CarrierStatus[], initialHistory: HistorySummary[] = []) {
  let carriers = initialCarriers.map((c) => ({ ...c }))
  let history = [...initialHistory]
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    if (url === '/api/carriers' && method === 'GET') {
      return Promise.resolve(mockResponse({ body: carriers }))
    }
    const putMatch = /^\/api\/carriers\/([^/]+)$/.exec(url)
    if (putMatch && method === 'PUT') {
      const provider = putMatch[1]!
      const body = JSON.parse(init!.body as string) as { environment: 'test' | 'production'; fields: Record<string, string> }
      const existing = carriers.find((c) => c.provider === provider)
      if (!existing) return Promise.resolve(mockResponse({ status: 404, body: { error: 'unknown_provider' } }))
      const fieldsSet = new Set([...existing.fields_set, ...Object.keys(body.fields)])
      // Mirrors the real API's `hint_field` (the row's own secret field, e.g.
      // `client_secret`), never "whichever field happened to be sent first".
      const hintField = HINT_FIELD[provider] ?? 'api_key'
      const hintSource = body.fields[hintField]
      const updated: CarrierStatus = {
        ...existing,
        connected: true,
        environment: body.environment,
        fields_set: [...fieldsSet].sort(),
        hint: hintSource ? hintSource.slice(-4) : existing.hint,
      }
      carriers = carriers.map((c) => (c.provider === provider ? updated : c))
      return Promise.resolve(mockResponse({ body: updated }))
    }
    if (putMatch && method === 'DELETE') {
      const provider = putMatch[1]!
      carriers = carriers.map((c) =>
        c.provider === provider ? { ...c, connected: false, environment: null, hint: null, fields_set: [], last_test: null } : c,
      )
      return Promise.resolve(mockResponse({ status: 204 }))
    }
    const testMatch = /^\/api\/carriers\/([^/]+)\/test$/.exec(url)
    if (testMatch && method === 'POST') {
      return Promise.resolve(mockResponse({ body: { ok: true, message: 'Fake carrier OK' } }))
    }
    if (url.startsWith('/api/quotes/history?') && method === 'GET') {
      return Promise.resolve(mockResponse({ body: { items: history, total: history.length } }))
    }
    if (url === '/api/quotes/history' && method === 'DELETE') {
      history = []
      return Promise.resolve(mockResponse({ status: 204 }))
    }
    const entryMatch = /^\/api\/quotes\/history\/([^/]+)$/.exec(url)
    if (entryMatch && method === 'GET') {
      const id = entryMatch[1]!
      const found = history.find((h) => h.id === id)
      if (!found) return Promise.resolve(mockResponse({ status: 404, body: { error: 'not_found' } }))
      return Promise.resolve(
        mockResponse({
          body: {
            id: found.id,
            created_at: found.created_at,
            tool: found.tool,
            kind: found.kind,
            request: {},
            response:
              found.kind === 'parcel'
                ? { schema_version: 1, quoted_at: found.created_at, lane: { from_zip: found.from_zip, to_zip: found.to_zip, residential: false }, packages: [], errors: [], meta: { timings_ms: {} } }
                : {
                    schema_version: 1,
                    quoted_at: found.created_at,
                    lane: { from_zip: found.from_zip, to_zip: found.to_zip, pickup_date: '2026-11-02', accessorials: [] },
                    estimate: { handling_units: [], shipment: { pallets: 1, weight_lb: 1, linear_ft: 1, volume_ltl_advisory: false, trucks_53ft: 1, trucks_basis: 'exact', ftl_suggested: false } },
                    ltl: [
                      {
                        provider: 'fedex',
                        carrier: 'FedEx Freight',
                        service_code: 'FXFE',
                        service_name: 'FedEx Freight Priority',
                        amount_cents: 48500,
                        currency: 'USD',
                        transit_days: 3,
                        rate_kind: 'account',
                        environment: 'test',
                        notes: [],
                        basis: 'quoted',
                      },
                    ],
                    ftl: [],
                    parcel: null,
                    compare: [],
                    errors: [],
                    meta: { timings_ms: {} },
                  },
          },
        }),
      )
    }
    return Promise.resolve(mockResponse({ status: 404, body: { error: 'not_found' } }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

beforeEach(() => {
  useShippingStore.setState(useShippingStore.getInitialState(), true)
})

afterEach(() => {
  vi.unstubAllGlobals()
  cleanup()
})

function openDialog() {
  useShippingStore.getState().setCarriersOpen(true)
}

describe('status text per row (spec §1.1, P-C3)', () => {
  it('shows all five states: Not connected, Connected · Test, Connected · Production, Error, and gated', async () => {
    const custom: CarrierStatus[] = [
      { ...CARRIERS_LIST[0]!, provider: 'easypost', connected: false, environment: null, hint: null, last_test: null, gates: {} },
      { ...CARRIERS_LIST[1]!, provider: 'usps', connected: true, environment: 'test', hint: '1234', last_test: { ok: true, at: 't', message: 'OK' }, gates: {} },
      { ...CARRIERS_LIST[0]!, provider: 'easypost2' as never, label: 'EasyPost 2', connected: true, environment: 'production', hint: '5678', last_test: { ok: true, at: 't', message: 'OK' }, gates: {} },
      { ...CARRIERS_LIST[2]!, provider: 'fedex', connected: true, environment: 'test', hint: '9999', last_test: { ok: false, at: 't', message: 'USPS credentials rejected' }, gates: {} },
      { ...CARRIERS_LIST[2]!, provider: 'loadsmart', connected: true, environment: 'test', hint: '0001', last_test: { ok: true, at: 't', message: 'parcel OK' }, gates: { ltl: 'FedEx Freight: available after connection setup' } },
    ]
    installFakeServer(custom)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()

    await waitFor(() => expect(screen.getAllByRole('listitem').length).toBe(5))
    const rows = screen.getAllByRole('listitem')
    expect(within(rows[0]!).getByText('Not connected')).toBeInTheDocument()
    expect(within(rows[1]!).getByText('Connected · Test')).toBeInTheDocument()
    expect(within(rows[1]!).getByText('••••1234')).toBeInTheDocument()
    expect(within(rows[2]!).getByText('Connected · Production')).toBeInTheDocument()
    expect(within(rows[3]!).getByText('Error: USPS credentials rejected')).toBeInTheDocument()
    expect(within(rows[4]!).getByText('Saved — quotes coming soon')).toBeInTheDocument()
    expect(within(rows[4]!).getByText('FedEx Freight: available after connection setup')).toBeInTheDocument()
  })

  it('does not show the gated text for a provider with a gate that is not connected', async () => {
    installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('Loadsmart')
    const loadsmartRow = screen.getByText('Loadsmart').closest('li')!
    expect(within(loadsmartRow).queryByText('Saved — quotes coming soon')).not.toBeInTheDocument()
  })

  it('renders each provider\'s help text verbatim with a Sign up link (spec §9, static content)', async () => {
    installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    for (const c of CARRIERS_LIST) {
      await screen.findByText(new RegExp(c.help_text.slice(0, 20)))
    }
    const signupLinks = screen.getAllByRole('link', { name: 'Sign up' })
    expect(signupLinks.length).toBe(CARRIERS_LIST.length)
    expect(signupLinks[0]).toHaveAttribute('target', '_blank')
    expect(signupLinks[0]).toHaveAttribute('rel', 'noopener noreferrer')
  })
})

describe('Connect/Edit flow (spec §1.1)', () => {
  it('Connect opens a form, saves, clears the secret input and shows the new hint', async () => {
    const user = userEvent.setup()
    const usps = CARRIERS_LIST.find((c) => c.provider === 'usps')!
    installFakeServer([usps])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('USPS')

    await user.click(screen.getByRole('button', { name: 'Connect' }))
    await user.type(screen.getByLabelText('Client ID'), 'cid-1')
    await user.type(screen.getByLabelText('Client secret'), 'EZTK_fake_0000')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(screen.getByText('••••0000')).toBeInTheDocument())
    expect(screen.queryByDisplayValue('EZTK_fake_0000')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Client secret')).not.toBeInTheDocument() // form closed
  })

  it('shows "Leave blank to keep the saved value" for an already-set secret, and a blank secret omits it from the PUT body', async () => {
    const user = userEvent.setup()
    const fedex = CARRIERS_LIST.find((c) => c.provider === 'fedex')!
    const fetchMock = installFakeServer([fedex])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('FedEx')

    await user.click(screen.getByRole('button', { name: 'Edit' }))
    expect(screen.getByText('Leave blank to keep the saved value.')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Account number'), 'acct-999')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      const putCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
      expect(putCall).toBeDefined()
      const body = JSON.parse(putCall![1]!.body as string)
      expect(body.fields.account_number).toBe('acct-999')
      expect(body.fields.client_secret).toBeUndefined()
    })
  })

  // Self-check: every carrier-form input has an accessible name (`getByLabelText`), not
  // just a visible label a sighted user happens to read next to it.
  it('every field in the Connect/Edit form has an accessible name', async () => {
    const user = userEvent.setup()
    const fedex = CARRIERS_LIST.find((c) => c.provider === 'fedex')!
    installFakeServer([fedex])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('FedEx')
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    for (const name of ['Client ID', 'Client secret', 'Account number', 'FedEx Freight account number (optional)']) {
      expect(screen.getByLabelText(name)).toBeInTheDocument()
    }
  })
})

describe('Test connection (spec §1.1)', () => {
  it('shows OK inline on success', async () => {
    const user = userEvent.setup()
    const easypost = CARRIERS_LIST.find((c) => c.provider === 'easypost')!
    installFakeServer([easypost])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')

    await user.click(screen.getByRole('button', { name: 'Test connection' }))
    await waitFor(() => expect(screen.getByRole('status', { name: '' })).toHaveTextContent('Fake carrier OK'))
  })

  it('shows the error message inline on failure', async () => {
    const user = userEvent.setup()
    const easypost = CARRIERS_LIST.find((c) => c.provider === 'easypost')!
    installFakeServer([easypost])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.endsWith('/test')) return Promise.resolve(mockResponse({ body: { ok: false, message: 'auth_failed' } }))
        return Promise.resolve(mockResponse({ body: [easypost] }))
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Test connection' }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('auth_failed'))
  })

  it('disables Test connection and Disconnect while not connected', async () => {
    const usps = { ...CARRIERS_LIST.find((c) => c.provider === 'usps')!, connected: false }
    installFakeServer([usps])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('USPS')
    expect(screen.getByRole('button', { name: 'Test connection' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Disconnect' })).toBeDisabled()
  })
})

describe('Disconnect (spec §1.1)', () => {
  it('asks for confirmation, then deletes and shows Not connected', async () => {
    const user = userEvent.setup()
    const easypost = CARRIERS_LIST.find((c) => c.provider === 'easypost')!
    installFakeServer([easypost])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('Connected · Test')

    await user.click(screen.getByRole('button', { name: 'Disconnect' }))
    expect(screen.getByText('Disconnect EasyPost?')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Confirm disconnect' }))

    await waitFor(() => expect(screen.getByText('Not connected')).toBeInTheDocument())
  })

  it('Cancel leaves the carrier connected', async () => {
    const user = userEvent.setup()
    const easypost = CARRIERS_LIST.find((c) => c.provider === 'easypost')!
    installFakeServer([easypost])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('Connected · Test')

    await user.click(screen.getByRole('button', { name: 'Disconnect' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.getByText('Connected · Test')).toBeInTheDocument()
  })
})

describe('Dialog shell: tabs, Escape, focus trap', () => {
  it('switches between Carriers and History tabs', async () => {
    const user = userEvent.setup()
    installFakeServer(CARRIERS_LIST, [])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')

    await user.click(screen.getByRole('tab', { name: 'History' }))
    expect(await screen.findByText('No quotes yet.')).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Carriers' }))
    expect(screen.getByText('EasyPost')).toBeInTheDocument()
  })

  it('Escape closes the dialog', async () => {
    installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByRole('dialog')

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(useShippingStore.getState().carriersOpen).toBe(false)
  })

  // R28 (W2-I2): the tablist names itself and wires each tab to its panel — a screen
  // reader otherwise announces an unnamed tablist and two unlabeled "tab panel" regions
  // (review-wave2-web.md I2).
  it('names the tablist and wires each tab to its panel via aria-controls/aria-labelledby', async () => {
    installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')

    const tablist = screen.getByRole('tablist')
    expect(tablist).toHaveAttribute('aria-label', 'Carriers dialog sections')

    const carriersTab = screen.getByRole('tab', { name: 'Carriers' })
    const panel = screen.getByRole('tabpanel')
    expect(carriersTab).toHaveAttribute('aria-controls', panel.id)
    expect(panel).toHaveAttribute('aria-labelledby', carriersTab.id)
  })

  // R28: roving tabindex (only the active tab is in the Tab sequence) + ArrowLeft/
  // ArrowRight/Home/End move and activate the focused tab, matching the WAI-ARIA tabs
  // pattern — the task brief's description of "the existing tabs pattern", though neither
  // of the codebase's two prior ARIA-tabs usages (CaseInputPanel.tsx, InnerCartonSection.tsx)
  // actually implements the arrow-key half of it (checked: both are click/aria-selected
  // only). This dialog adds it per the explicit ask, going one step beyond those two.
  it('roving tabindex: only the selected tab is focusable via Tab; arrow keys move and activate', async () => {
    const user = userEvent.setup()
    installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')

    const carriersTab = screen.getByRole('tab', { name: 'Carriers' })
    const historyTab = screen.getByRole('tab', { name: 'History' })
    expect(carriersTab).toHaveAttribute('tabindex', '0')
    expect(historyTab).toHaveAttribute('tabindex', '-1')

    carriersTab.focus()
    await user.keyboard('{ArrowRight}')
    expect(historyTab).toHaveFocus()
    expect(historyTab).toHaveAttribute('aria-selected', 'true')
    expect(historyTab).toHaveAttribute('tabindex', '0')
    expect(carriersTab).toHaveAttribute('tabindex', '-1')
    expect(await screen.findByText('No quotes yet.')).toBeInTheDocument()

    await user.keyboard('{Home}')
    expect(carriersTab).toHaveFocus()
    expect(carriersTab).toHaveAttribute('aria-selected', 'true')
  })

  // R27 (W2-C1): the fix is a real unmount, not just hidden JSX — proven here by the
  // Carriers list query re-entering its loading state on reopen (a component that was
  // merely toggling `display` would keep the already-fetched data and never show
  // "Loading…" again; a genuinely unmounted-then-remounted `useCarriers()` query does).
  it('unmounts the dialog body on close — reopening shows a fresh loading state, not cached JSX', async () => {
    const fetchMock = installFakeServer(CARRIERS_LIST)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')
    const callsWhileOpen = fetchMock.mock.calls.length

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByText('EasyPost')).not.toBeInTheDocument() // the body's JSX is gone, not just hidden

    openDialog()
    await screen.findByText('EasyPost')
    // a genuinely fresh `useCarriers()` mount re-issues the GET; a hidden-but-still-mounted
    // component would still have its old TanStack Query observer and wouldn't refetch.
    expect(fetchMock.mock.calls.length).toBeGreaterThan(callsWhileOpen)
  })

  // Spec M2 / W2-I2: focus returns to the element that opened the dialog on every close
  // path — Escape, the × button, and the backdrop — not left on `<body>`.
  it('returns focus to the opener on Escape, the close button and the backdrop', async () => {
    const user = userEvent.setup()
    installFakeServer(CARRIERS_LIST)

    function Harness() {
      return (
        <>
          <button type="button" onClick={openDialog}>
            Open 1
          </button>
          <button type="button" onClick={openDialog}>
            Open 2
          </button>
          <button type="button" onClick={openDialog}>
            Open 3
          </button>
          <CarriersDialog />
        </>
      )
    }
    render(<Harness />, { wrapper: makeWrapper() })

    const open1 = screen.getByRole('button', { name: 'Open 1' })
    open1.focus()
    await user.click(open1)
    await screen.findByText('EasyPost')
    fireEvent.keyDown(document, { key: 'Escape' })
    await waitFor(() => expect(open1).toHaveFocus())

    const open2 = screen.getByRole('button', { name: 'Open 2' })
    open2.focus()
    await user.click(open2)
    await screen.findByText('EasyPost')
    await user.click(screen.getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(open2).toHaveFocus())

    const open3 = screen.getByRole('button', { name: 'Open 3' })
    open3.focus()
    await user.click(open3)
    await screen.findByText('EasyPost')
    await user.click(document.querySelector('.dialog-backdrop')!)
    await waitFor(() => expect(open3).toHaveFocus())
  })
})

describe('Quote history tab (spec §1.5)', () => {
  const HISTORY: HistorySummary[] = [
    { id: 'h1', created_at: '2026-10-29T18:05:00Z', tool: 'pallet', kind: 'freight', from_zip: '93101', to_zip: '10001', cheapest_cents: 48500, providers: ['fedex'] },
  ]

  it('lists, expands to the full lines table, and shows the CSV link', async () => {
    const user = userEvent.setup()
    installFakeServer(CARRIERS_LIST, HISTORY)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')
    await user.click(screen.getByRole('tab', { name: 'History' }))

    await screen.findByText('93101 → 10001')
    expect(screen.getByText('$485.00')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Export CSV' })).toHaveAttribute('href', '/api/quotes/history.csv')

    await user.click(screen.getByText('93101 → 10001'))
    await waitFor(() => expect(screen.getByText('FedEx Freight Priority')).toBeInTheDocument())
    expect(screen.getByText('TEST')).toBeInTheDocument()
  })

  it('shows "No quotes yet." when history is empty', async () => {
    installFakeServer(CARRIERS_LIST, [])
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    const user = userEvent.setup()
    await screen.findByText('EasyPost')
    await user.click(screen.getByRole('tab', { name: 'History' }))
    expect(await screen.findByText('No quotes yet.')).toBeInTheDocument()
  })

  it('Clear history asks for confirmation, then clears', async () => {
    const user = userEvent.setup()
    installFakeServer(CARRIERS_LIST, HISTORY)
    render(<CarriersDialog />, { wrapper: makeWrapper() })
    openDialog()
    await screen.findByText('EasyPost')
    await user.click(screen.getByRole('tab', { name: 'History' }))
    await screen.findByText('93101 → 10001')

    await user.click(screen.getByRole('button', { name: 'Clear history' }))
    expect(screen.getByText('Clear all quote history?')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Confirm clear' }))

    await waitFor(() => expect(screen.getByText('No quotes yet.')).toBeInTheDocument())
  })
})

describe('App-level (spec acceptance 10): TopBar → dialog → connect fake → test OK → Escape closes', () => {
  beforeEach(() => {
    useAppStore.setState(useAppStore.getInitialState(), true)
    vi.mocked(api.solveRequest).mockReset()
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
  })

  it('opens the dialog from the top bar, connects the fake provider, tests OK, then Escape closes and leaves no secret in the DOM', async () => {
    const user = userEvent.setup()
    const fake: CarrierStatus = {
      provider: 'fake',
      label: 'Test carrier (fake)',
      modes: ['parcel', 'ltl', 'ftl'],
      connected: false,
      environment: null,
      hint: null,
      fields_set: [],
      last_test: null,
      gates: {},
      help_text: 'Test carrier: deterministic fake rates for development and e2e only.',
      signup_url: 'https://example.invalid/',
    }
    installFakeServer([fake])

    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Carriers' }))

    const dialog = await screen.findByRole('dialog', { name: 'Carriers' })
    await within(dialog).findByText('Test carrier (fake)')

    await user.click(within(dialog).getByRole('button', { name: 'Connect' }))
    await user.type(within(dialog).getByLabelText('API key'), 'fake-key-0000')
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(within(dialog).getByText('••••0000')).toBeInTheDocument())
    expect(screen.queryByDisplayValue('fake-key-0000')).not.toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: 'Test connection' }))
    await waitFor(() => expect(within(dialog).getByRole('status')).toHaveTextContent('Fake carrier OK'))

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByDisplayValue('fake-key-0000')).not.toBeInTheDocument()
  })
})
