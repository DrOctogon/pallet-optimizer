import { useEffect, useState } from 'react'

/** Default "this is taking a while" threshold (task W8, controller ruling R11): the Case
 * Designer's pallet search can legitimately run from ~11s to ~135s for very small products,
 * so 3s is long enough to skip transient/fast requests but short enough to reassure the user
 * before a slow one finishes. */
export const LONG_RUNNING_THRESHOLD_MS = 3000

/**
 * True once `isActive` has been continuously true for more than `thresholdMs` (3s default).
 *
 * `resetKey` identifies *which* request `isActive` refers to. Pass the thing that changes
 * every time a new request starts — e.g. the query's cache key — so that if `isActive` never
 * drops to `false` between an old request being superseded and a new one starting (the two
 * can overlap under TanStack Query), the elapsed timer still restarts for the new request
 * instead of carrying over the old one's progress. `isActive` turning `false` (resolve, error,
 * or abort) always clears the result immediately, regardless of `resetKey`.
 *
 * Generic on purpose: this file has no case-design-specific logic, so it can gate any other
 * slow in-flight request the same way without duplicating the timer.
 */
export function useLongRunning(isActive: boolean, resetKey?: unknown, thresholdMs: number = LONG_RUNNING_THRESHOLD_MS): boolean {
  const [isLongRunning, setIsLongRunning] = useState(false)

  useEffect(() => {
    if (!isActive) {
      setIsLongRunning(false)
      return
    }
    // Always clear first: a `resetKey` change while still active (mid-flight input change)
    // must drop any already-elapsed notice before the fresh timer below can re-arm it.
    setIsLongRunning(false)
    const id = setTimeout(() => setIsLongRunning(true), thresholdMs)
    return () => clearTimeout(id)
  }, [isActive, resetKey, thresholdMs])

  return isLongRunning
}
