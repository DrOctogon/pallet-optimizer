import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createVehicle, deleteVehicle, listVehicles } from './vehicleApi.ts'
import type { CustomVehicle } from './vehicleApi.ts'
import type { Vehicle } from './vehicleSchema.ts'
import { ApiError } from './api.ts'

export type UseVehiclesResult = {
  data?: { presets: Vehicle[]; custom: CustomVehicle[] }
  isLoading: boolean
  error: ApiError | null
  createVehicle: (v: Vehicle) => Promise<CustomVehicle>
  deleteVehicle: (id: string) => Promise<void>
}

const QUERY_KEY = ['vehicles']

/** Vehicle catalog (§9 "New vehicle…" / "My vehicles"): `listVehicles` via TanStack Query,
 * with create and delete mutations that invalidate it (mirrors `PalletPicker`'s save/delete). */
export function useVehicles(): UseVehiclesResult {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: QUERY_KEY, queryFn: listVehicles })

  const createMutation = useMutation({
    mutationFn: createVehicle,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: QUERY_KEY }),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteVehicle,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: QUERY_KEY }),
  })

  return {
    data: query.data,
    isLoading: query.isLoading,
    error: (query.error as ApiError | null) ?? null,
    createVehicle: createMutation.mutateAsync,
    deleteVehicle: deleteMutation.mutateAsync,
  }
}
