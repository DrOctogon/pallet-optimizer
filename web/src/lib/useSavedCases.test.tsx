import { describe, expect, it, vi } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { useSavedCases } from './useSavedCases.ts'
import * as casesApi from './casesApi.ts'
import type { CustomCase } from './caseSchema.ts'

vi.mock('./casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

const sampleCase: CustomCase = {
  id: 'case-1',
  name: 'My case',
  basis: 'inside',
  dims_mm: { length: 400, width: 150, height: 200 },
  style: 'rsc',
  board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
  allowances: null,
  blank: { joint_mm: 35, flap_gap_mm: 3 },
  dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
  rounding_mm: 1,
  version: 1,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

describe('useSavedCases', () => {
  it('queries the ["cases"] key via listCases and returns the array', async () => {
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase])

    const { result } = renderHook(() => useSavedCases(), { wrapper })

    await waitFor(() => expect(result.current.data).toEqual([sampleCase]))
    expect(casesApi.listCases).toHaveBeenCalledTimes(1)
  })
})
