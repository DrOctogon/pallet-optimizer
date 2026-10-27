import { useAppStore } from '../state/store.ts'

/** Mode switch (§8): a segmented control, same component pattern as the unit toggle
 * in `TopBar`. Lives in the app header for all three modes so the user can always switch. */
export function ModeSwitch() {
  const mode = useAppStore((s) => s.mode)
  const setMode = useAppStore((s) => s.setMode)

  return (
    <div className="mode-switch unit-toggle" role="group" aria-label="Mode">
      <button type="button" aria-pressed={mode === 'pallet'} onClick={() => setMode('pallet')}>
        Pallet
      </button>
      <button type="button" aria-pressed={mode === 'case'} onClick={() => setMode('case')}>
        Case design
      </button>
      <button type="button" aria-pressed={mode === 'mixed'} onClick={() => setMode('mixed')}>
        Mixed pallet
      </button>
    </div>
  )
}
