import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { vehicleLoad } from './vehicleApi.ts'
import type { VehicleLoadInputs, VehicleLoadResult } from './vehicleSchema.ts'
import { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'

const DEBOUNCE_MS = 300

export type VehicleLoadErrorKind = 'too_many_footprints' | 'other'

export type UseVehicleLoadError = { kind: VehicleLoadErrorKind; message: string }

export type UseVehicleLoadResult = {
  data?: VehicleLoadResult
  error: UseVehicleLoadError | null
  isFetching: boolean
  /** True only when `data` is a real response for the current, settled inputs — never for a
   * stale `keepPreviousData` placeholder shown while a newer request is in flight, and never
   * while `inputs` is null (no vehicle picked). */
  isCurrent: boolean
}

/** Maps a 422 whose `loc` ends in `["loads"]` (too many distinct footprints, §6.4) to
 * `kind: "too_many_footprints"`; every other `ApiError` maps to `kind: "other"`. */
function mapError(error: unknown): UseVehicleLoadError | null {
  if (!(error instanceof ApiError)) return null
  if (error.status === 422) {
    const body = error.body as { detail?: Array<{ loc?: unknown[]; msg?: string }> } | null
    const match = body?.detail?.find((d) => Array.isArray(d.loc) && d.loc[d.loc.length - 1] === 'loads')
    if (match) {
      const msg = typeof match.msg === 'string' ? match.msg.replace(/^Value error,\s*/, '') : error.message
      return { kind: 'too_many_footprints', message: msg }
    }
  }
  return { kind: 'other', message: error.message }
}

/**
 * Debounces `inputs` by 300ms, then auto-requests `/api/vehicle-load` via TanStack Query
 * (spec §9 "Rank by units per vehicle" / Review Focus 5). Mirrors `useCaseDesign`'s debounce
 * and `isCurrent` definition exactly, with one addition: `inputs === null` (no vehicle picked,
 * §9.1) disables the query entirely and `isCurrent` is always false. The query key is the full
 * canonical JSON of `inputs` (`stableKey`), so a stale response for an earlier vehicle/gap/
 * rotation combination can never overwrite the result for the current one.
 */
export function useVehicleLoad(inputs: VehicleLoadInputs | null): UseVehicleLoadResult {
  const [debouncedInputs, setDebouncedInputs] = useState<VehicleLoadInputs | null>(inputs)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    setSettled(false)
    const id = setTimeout(() => {
      setDebouncedInputs(inputs)
      setSettled(true)
    }, DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [inputs])

  const query = useQuery({
    queryKey: ['vehicle-load', debouncedInputs ? stableKey(debouncedInputs) : null],
    queryFn: ({ signal }) => vehicleLoad(debouncedInputs!, signal),
    enabled: debouncedInputs !== null && settled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

  const isCurrent =
    settled &&
    debouncedInputs !== null &&
    inputs !== null &&
    query.data !== undefined &&
    !query.isPlaceholderData &&
    stableKey(debouncedInputs) === stableKey(inputs)

  return {
    data: query.data,
    isFetching: query.isFetching,
    error: mapError(query.error),
    isCurrent,
  }
}
