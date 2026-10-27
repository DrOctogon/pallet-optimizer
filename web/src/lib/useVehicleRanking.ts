import { useEffect, useMemo, useState } from 'react'
import { useVehicleLoad } from './useVehicleLoad.ts'
import type { UnitLoad, VehicleLoadInputs, VehicleSettings } from './vehicleSchema.ts'

/** One App-owned request serves ranking, the selected viewer and export freshness. */
export function useVehicleRanking(settings: VehicleSettings | null, loads: UnitLoad[], isCurrent: boolean, onChange: (settings: VehicleSettings) => void, contextKey: string) {
  // Selection and display units are not vehicle API fields. Even geometrically identical
  // patterns must lose freshness during the debounce after the user changes context.
  const [settledContext, setSettledContext] = useState(contextKey)
  useEffect(() => {
    const id = setTimeout(() => setSettledContext(contextKey), 300)
    return () => clearTimeout(id)
  }, [contextKey])
  const contextCurrent = settledContext === contextKey
  const request = useMemo<VehicleLoadInputs | null>(() => settings && loads.length && isCurrent ? {
    schema_version: 1, mode: 'vehicle_load', vehicle: settings.vehicle,
    loads: [...new Map(loads.map(load => [load.key, load])).values()],
    gap_mm: settings.gap_mm, allow_rotation: settings.allow_rotation,
  } : null, [settings, loads, isCurrent])
  const query = useVehicleLoad(request)
  const [rankError, setRankError] = useState<string | null>(null)
  useEffect(() => {
    // Fix round 1 (W7 review, Important): guard every branch on `rank_by_vehicle` being
    // on. Without this guard, clearing `rankError` whenever `query.error` was falsy also
    // fired for the unrelated background single-load request that keeps running while
    // ranking is off (used for the viewer/export freshness), wiping the still-correct
    // §9.1 message the moment the switch was turned off — before the user ever retried.
    if (!settings?.rank_by_vehicle) return
    if (query.error?.kind === 'too_many_footprints') {
      const count = query.error.message.match(/has (\d+) distinct pallet footprints/)?.[1]
      setRankError(count ? `Too many different pallet footprints to rank at once (${count}, limit 50); filter the table or turn off overhang.` : query.error.message)
      onChange({ ...settings, rank_by_vehicle: false })
    } else {
      // Ranking turned on again, the request inputs changed, or the retry simply
      // succeeded: the stale message must not keep rendering (role="alert") next to a
      // working switch.
      setRankError(null)
    }
  }, [query.error?.kind, query.error?.message, settings, onChange])
  const current = isCurrent && contextCurrent && query.isCurrent
  return { query: { ...query, isCurrent: current }, rankError, current: isCurrent && (!settings || current) }
}
