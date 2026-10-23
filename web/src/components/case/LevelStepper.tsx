import { useEffect, useState } from 'react'
import { useCaseStore } from '../../state/caseStore.ts'

type SegmentId = 'product' | 'inner' | 'case' | 'pallet' | 'vehicle'

type Segment = { id: SegmentId; label: string; optional: boolean }

const SEGMENTS: Segment[] = [
  { id: 'product', label: 'Product', optional: false },
  { id: 'inner', label: 'Inner carton (optional)', optional: true },
  { id: 'case', label: 'Case', optional: false },
  { id: 'pallet', label: 'Pallet', optional: false },
  { id: 'vehicle', label: 'Vehicle (optional)', optional: true },
]

/** Scrolls to and focuses `#case-section-<id>`, if it exists. `scrollIntoView` isn't
 * implemented in jsdom, so it's called optionally — a no-op there, real in the browser. */
function focusSection(id: SegmentId) {
  const el = document.getElementById(`case-section-${id}`)
  if (!el) return
  el.scrollIntoView?.({ block: 'nearest' })
  el.focus()
}

/**
 * Level stepper (§9): a compact, always-visible line above the Case Designer's left
 * panel — "Product · Inner carton (optional) · Case · Pallet · Vehicle (optional)".
 * Each segment is a button that scrolls to and focuses its `#case-section-<id>` target
 * (`CaseInputPanel.tsx` owns the ids). The optional Inner and Vehicle segments show "off"
 * until used: Inner once `inputs.inner` is set, Vehicle once a vehicle is picked
 * (`vehicleLoad`). The Vehicle section doesn't exist yet (tasks W4/W7 land it later), so
 * its button additionally stays disabled until `#case-section-vehicle` is present in the
 * DOM — checked once after mount (an `useEffect`, since the sibling section commits to the
 * real DOM in the same pass as this component; reading it during render would always see
 * "not there yet"). Each button's accessible name is `"<label> section"` rather than the
 * bare visible label: slice 1's `ModeSwitch` already has a "Pallet" button in the same
 * app header, and an un-suffixed name here would collide with it for screen readers and
 * `getByRole` queries alike.
 */
export function LevelStepper() {
  const inner = useCaseStore((s) => s.inputs.inner)
  const vehicleLoad = useCaseStore((s) => s.vehicleLoad)
  const [hasVehicleSection, setHasVehicleSection] = useState(false)

  useEffect(() => {
    setHasVehicleSection(document.getElementById('case-section-vehicle') !== null)
  }, [])

  function isOff(segment: Segment): boolean {
    if (!segment.optional) return false
    if (segment.id === 'inner') return inner === null
    if (segment.id === 'vehicle') return !hasVehicleSection || vehicleLoad === null
    return false
  }

  return (
    <nav className="level-stepper" aria-label="Case Designer sections">
      {SEGMENTS.map((segment) => {
        const disabled = segment.id === 'vehicle' && !hasVehicleSection
        return (
          <button
            key={segment.id}
            type="button"
            disabled={disabled}
            aria-label={`${segment.label} section`}
            onClick={() => focusSection(segment.id)}
          >
            {segment.label}
            {isOff(segment) && <span> · off</span>}
          </button>
        )
      })}
    </nav>
  )
}
