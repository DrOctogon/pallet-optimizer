import { useQuery } from '@tanstack/react-query'
import { listCases } from './casesApi.ts'
import type { CustomCase } from './caseSchema.ts'

/** Saved custom cases ("My cases", §8/§4.3a), fetched via `listCases()`. Query key: `['cases']`. */
export function useSavedCases() {
  return useQuery<CustomCase[]>({ queryKey: ['cases'], queryFn: listCases })
}
