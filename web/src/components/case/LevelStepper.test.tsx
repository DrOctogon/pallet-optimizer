import { beforeEach, describe, expect, it } from 'vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { afterEach } from 'vitest'
import { LevelStepper } from './LevelStepper.tsx'
import { useCaseStore } from '../../state/caseStore.ts'
import { newInnerSpec } from '../../lib/paperboardDefaults.ts'

/** Renders the stepper alongside stand-in section targets, mirroring how
 * `CaseInputPanel` wraps its sections in `#case-section-<id>` elements. */
function renderWithSections(extra?: ReactNode) {
  return render(
    <div>
      <LevelStepper />
      <div id="case-section-product" tabIndex={-1}>
        product
      </div>
      <div id="case-section-inner" tabIndex={-1}>
        inner
      </div>
      <div id="case-section-case" tabIndex={-1}>
        case
      </div>
      <div id="case-section-pallet" tabIndex={-1}>
        pallet
      </div>
      {extra}
    </div>,
  )
}

beforeEach(() => {
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

afterEach(() => {
  cleanup()
})

describe('LevelStepper — segments', () => {
  it('shows all five segments with the spec wording', () => {
    renderWithSections()
    expect(screen.getByRole('button', { name: /^Product section$/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Inner carton \(optional\)/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Case section$/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Pallet section$/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Vehicle \(optional\)/ })).toBeInTheDocument()
  })

  it('every segment button has an accessible name', () => {
    renderWithSections()
    for (const button of screen.getAllByRole('button')) {
      expect(button).toHaveAccessibleName()
    }
  })
})

describe('LevelStepper — optional segments show "off" until used', () => {
  it('Inner shows "off" while inputs.inner is null, and drops it once an inner is set', () => {
    renderWithSections()
    expect(screen.getByRole('button', { name: /Inner carton \(optional\)/ })).toHaveTextContent(/off/i)

    act(() => {
      useCaseStore.getState().setInner(newInnerSpec())
    })
    expect(screen.getByRole('button', { name: /Inner carton \(optional\)/ })).not.toHaveTextContent(/off/i)
  })

  it('Vehicle is disabled and shows "off" when the vehicle section does not exist yet', () => {
    renderWithSections()
    const button = screen.getByRole('button', { name: /Vehicle \(optional\)/ })
    expect(button).toBeDisabled()
    expect(button).toHaveTextContent(/off/i)
  })

  it('Vehicle is enabled once its section exists, and drops "off" once a vehicle is picked', () => {
    renderWithSections(
      <div id="case-section-vehicle" tabIndex={-1}>
        vehicle
      </div>,
    )
    const button = screen.getByRole('button', { name: /Vehicle \(optional\)/ })
    expect(button).not.toBeDisabled()
    expect(button).toHaveTextContent(/off/i)

    act(() => {
      useCaseStore.getState().setVehicleLoad({
        vehicle: { key: 'v', name: 'V', kind: 'container', inside_mm: { length: 1, width: 1, height: 1 }, door_mm: { width: 1, height: 1 }, max_payload_kg: 1, source: '' },
        gap_mm: 0,
        allow_rotation: true,
        rank_by_vehicle: false,
      })
    })
    expect(screen.getByRole('button', { name: /Vehicle \(optional\)/ })).not.toHaveTextContent(/off/i)
  })
})

describe('LevelStepper — clicking a segment', () => {
  it('scrolls to and focuses the Case section', async () => {
    const user = userEvent.setup()
    renderWithSections()
    await user.click(screen.getByRole('button', { name: /^Case section$/ }))
    expect(document.activeElement).toBe(document.getElementById('case-section-case'))
  })

  it('does nothing (no throw) when Vehicle is clicked but disabled', async () => {
    const user = userEvent.setup()
    renderWithSections()
    await user.click(screen.getByRole('button', { name: /Vehicle \(optional\)/ }))
    expect(document.activeElement).not.toBe(document.getElementById('case-section-vehicle'))
  })
})
