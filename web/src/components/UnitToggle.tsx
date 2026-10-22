import { useAppStore } from '../state/store.ts'

/**
 * The Imperial/Metric segmented control (V1 fix round 2, controller finding 2: Case mode
 * had no unit toggle at all because `CaseActions` replaced the whole pallet top-bar row,
 * including `PalletTopBar`'s own `.unit-toggle`). Shared by `PalletTopBar` (pallet mode)
 * and `CaseActions` (case mode) so both read/write the ONE global `useAppStore.unitSystem`
 * — every case-designer formatter (`CandidateTable`, `CaseNotices`, `CaseInputPanel`, …)
 * already reads that same store value (spec §8: the units toggle is global, not
 * per-mode), so this component only has to render the control; no new store field needed.
 * Markup/classes/aria are identical to the inline block `PalletTopBar` always rendered, so
 * extracting this changes no DOM in pallet mode.
 */
export function UnitToggle() {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const setUnitSystem = useAppStore((s) => s.setUnitSystem)
  return (
    <div className="unit-toggle" role="group" aria-label="Units">
      <button type="button" aria-pressed={unitSystem === 'imperial'} onClick={() => setUnitSystem('imperial')}>
        Imperial
      </button>
      <button type="button" aria-pressed={unitSystem === 'metric'} onClick={() => setUnitSystem('metric')}>
        Metric
      </button>
    </div>
  )
}
