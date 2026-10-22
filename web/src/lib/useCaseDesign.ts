import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useCaseStore } from '../state/caseStore.ts'
import { caseDesignInputsSchema } from './caseSchema.ts'
import type { CaseDesignInputs, CaseDesignResult } from './caseSchema.ts'
import { designCases } from './caseApi.ts'
import type { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'

const DEBOUNCE_MS = 300

export type UseCaseDesignResult = {
  data?: CaseDesignResult
  error: ApiError | null
  isFetching: boolean
  /** True only when `data` is a real response for the current, settled inputs — never
   * for a stale `keepPreviousData` placeholder shown while a newer design is in flight. */
  isCurrent: boolean
}

/**
 * Debounces the case store's `inputs` by 300ms, then auto-designs via TanStack Query. Mirrors
 * slice 1's `useSolve` exactly (same debounce, same `isCurrent` definition) so a stale (slow)
 * response for an earlier set of inputs can never overwrite the result for newer inputs.
 */
export function useCaseDesign(): UseCaseDesignResult {
  const inputs = useCaseStore((s) => s.inputs)
  const [debouncedInputs, setDebouncedInputs] = useState<CaseDesignInputs>(inputs)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    setSettled(false)
    const id = setTimeout(() => {
      setDebouncedInputs(inputs)
      setSettled(true)
    }, DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [inputs])

  const enabled = caseDesignInputsSchema.safeParse(inputs).success

  const query = useQuery({
    queryKey: ['case-design', stableKey(debouncedInputs)],
    queryFn: ({ signal }) => designCases(debouncedInputs, signal),
    enabled: enabled && settled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

  // See useSolve.ts for why `settled` and the `stableKey` equality check are both required, not
  // just `data !== undefined && !isPlaceholderData`.
  const isCurrent =
    settled &&
    query.data !== undefined &&
    !query.isPlaceholderData &&
    stableKey(debouncedInputs) === stableKey(inputs)

  return {
    data: query.data,
    isFetching: query.isFetching,
    error: (query.error as ApiError | null) ?? null,
    isCurrent,
  }
}
