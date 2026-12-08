import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { QueryClient } from '@tanstack/react-query'
import { useShippingStore } from './state/shippingStore.ts'
import { useAppStore } from './state/store.ts'
import { makeResult } from './test/factories.ts'
import * as api from './lib/api.ts'
import type { CarrierStatus } from './lib/shippingSchema.ts'

// R27 (W2-C1): the review's C1 finding is specifically that the fix never fires in the
// *real, running app* — `CarriersDialog` was mounted once, unconditionally, at the app
// root, so `useCarriers()`'s mutation observer never detached and the saved secret sat in
// the TanStack mutation cache for the rest of the session after the dialog "closed". Every
// prior regression test (`shippingApi.test.ts`'s R23 tests, `CarriersDialog.test.tsx`'s own
// render) either called `unmount()` directly or never inspected the mutation cache at all —
// neither is the real app's mount path. This file renders the literal `<App/>` component
// (same entry point production uses) and reads the *actual* `QueryClient` App builds for
// itself, captured by wrapping the `QueryClient` constructor — the only way to get at it
// without changing App.tsx's own composition (it creates its client in a `useState`
// initializer and never exposes it).
vi.mock('./lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

const capturedClients: QueryClient[] = []
vi.mock('@tanstack/react-query', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@tanstack/react-query')>()
  class CapturingQueryClient extends actual.QueryClient {
    constructor(...args: ConstructorParameters<typeof actual.QueryClient>) {
      super(...args)
      capturedClients.push(this)
    }
  }
  return { ...actual, QueryClient: CapturingQueryClient }
})

// Static import after the mocks: Vitest/esbuild hoists `vi.mock` calls above imports
// regardless of source order, so `App` below already resolves against the mocked modules.
import App from './App.tsx'

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return { ok: status >= 200 && status < 300, status, statusText: 'Error', json: async () => body }
}

const SECRET = 'fake-key-0000'

const FAKE_PROVIDER: CarrierStatus = {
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

/** Same tiny fake server shape as `CarriersDialog.test.tsx`'s own `installFakeServer`,
 * trimmed to just carriers GET/PUT since that's all this file's flow needs. */
function installFakeServer() {
  let carrier = { ...FAKE_PROVIDER }
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    if (url === '/api/carriers' && method === 'GET') {
      return Promise.resolve(mockResponse({ body: [carrier] }))
    }
    if (url === '/api/carriers/fake' && method === 'PUT') {
      const body = JSON.parse(init!.body as string) as { environment: 'test' | 'production'; fields: Record<string, string> }
      carrier = { ...carrier, connected: true, environment: body.environment, fields_set: ['api_key'], hint: (body.fields.api_key ?? '').slice(-4) }
      return Promise.resolve(mockResponse({ body: carrier }))
    }
    if (url === '/api/carriers/fake/test' && method === 'POST') {
      return Promise.resolve(mockResponse({ body: { ok: true, message: 'Fake carrier OK' } }))
    }
    if (url.startsWith('/api/quotes/history?') && method === 'GET') {
      return Promise.resolve(mockResponse({ body: { items: [], total: 0 } }))
    }
    return Promise.resolve(mockResponse({ status: 404, body: { error: 'not_found' } }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function mutationCacheSerialized(client: QueryClient): string {
  const mutations = client.getMutationCache().getAll()
  return JSON.stringify(mutations.map((m) => ({ variables: m.state.variables, data: m.state.data })))
}

function latestQueryClient(): QueryClient {
  const client = capturedClients[capturedClients.length - 1]
  if (!client) throw new Error('App did not construct a QueryClient')
  return client
}

beforeEach(() => {
  capturedClients.length = 0
  useShippingStore.setState(useShippingStore.getInitialState(), true)
  useAppStore.setState(useAppStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset()
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
})

afterEach(() => {
  vi.unstubAllGlobals()
  cleanup()
})

describe('App — Carriers dialog secret never lingers in the mutation cache (R27, W2-C1)', () => {
  it('has no secret in the mutation cache immediately after a successful save, even while the dialog stays open', async () => {
    installFakeServer()
    const user = userEvent.setup()
    render(<App />)
    const client = latestQueryClient()

    await user.click(screen.getByRole('button', { name: 'Carriers' }))
    const dialog = await screen.findByRole('dialog', { name: 'Carriers' })
    await within(dialog).findByText('Test carrier (fake)')

    await user.click(within(dialog).getByRole('button', { name: 'Connect' }))
    await user.type(within(dialog).getByLabelText('API key'), SECRET)
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(within(dialog).getByText('••••0000')).toBeInTheDocument())

    // The dialog is still open (no Escape/close yet) — R27's `mutation.reset()` after a
    // successful save is what has to clear this, not the unmount path.
    await waitFor(() => expect(mutationCacheSerialized(client)).not.toContain(SECRET))
  })

  it('has no secret anywhere in the mutation cache after reopen -> save -> close (Escape, then the close button)', async () => {
    installFakeServer()
    const user = userEvent.setup()
    render(<App />)
    const client = latestQueryClient()

    // Round 1: open, connect, save, close via Escape.
    await user.click(screen.getByRole('button', { name: 'Carriers' }))
    let dialog = await screen.findByRole('dialog', { name: 'Carriers' })
    await within(dialog).findByText('Test carrier (fake)')
    await user.click(within(dialog).getByRole('button', { name: 'Connect' }))
    await user.type(within(dialog).getByLabelText('API key'), SECRET)
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(within(dialog).getByText('••••0000')).toBeInTheDocument())

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await waitFor(() => expect(mutationCacheSerialized(client)).not.toContain(SECRET))

    // Round 2: reopen, edit + save again (a second secret value), close via the × button.
    const secret2 = 'fake-key-1111'
    await user.click(screen.getByRole('button', { name: 'Carriers' }))
    dialog = await screen.findByRole('dialog', { name: 'Carriers' })
    await within(dialog).findByText('Test carrier (fake)')
    await user.click(within(dialog).getByRole('button', { name: 'Edit' }))
    await user.type(within(dialog).getByLabelText('API key'), secret2)
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(within(dialog).getByText('••••1111')).toBeInTheDocument())

    await user.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    // "advance timers" (brief's wording): the scheduled 0ms gcTime eviction runs on a real
    // macrotask, not a fake timer in this suite — `waitFor` polls until it fires.
    await waitFor(() => {
      const serialized = mutationCacheSerialized(client)
      expect(serialized).not.toContain(SECRET)
      expect(serialized).not.toContain(secret2)
    })
  })
})
