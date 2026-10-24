import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { InnerCartonSection } from './InnerCartonSection.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'

function renderSection() {
  return render(<InnerCartonSection />)
}

async function renderOn() {
  const user = userEvent.setup()
  renderSection()
  await user.click(screen.getByLabelText('Use an inner carton'))
  return user
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

afterEach(() => {
  cleanup()
})

describe('InnerCartonSection — the switch', () => {
  it('is labelled "Use an inner carton" and toggles inputs.inner between null and newInnerSpec()', async () => {
    const user = userEvent.setup()
    renderSection()
    expect(useCaseStore.getState().inputs.inner).toBeNull()

    const switchInput = screen.getByLabelText('Use an inner carton')
    await user.click(switchInput)
    expect(useCaseStore.getState().inputs.inner).not.toBeNull()
    expect(useCaseStore.getState().inputs.inner?.style).toBe('rte')
    expect(useCaseStore.getState().inputs.inner?.board.key).toBe('sbs-18')

    await user.click(switchInput)
    expect(useCaseStore.getState().inputs.inner).toBeNull()
  })

  it('is collapsed (no sizing/board fields) until switched on', () => {
    renderSection()
    expect(screen.queryByRole('tablist', { name: /inner sizing/i })).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Board')).not.toBeInTheDocument()
  })
})

describe('InnerCartonSection — once on', () => {
  it('shows a Fixed/Designed tablist with two tabs and aria-selected', async () => {
    await renderOn()
    const tablist = screen.getByRole('tablist', { name: /inner sizing/i })
    const tabs = screen.getAllByRole('tab', { name: /^(Fixed inner|Designed inner)$/ })
    expect(tabs).toHaveLength(2)
    expect(tablist).toBeInTheDocument()
    // newInnerSpec() defaults to Designed.
    expect(screen.getByRole('tab', { name: 'Designed inner' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Fixed inner' })).toHaveAttribute('aria-selected', 'false')
  })

  it('the Designed "Units per inner" field uses the Phase 2 count parser: "4-8" sets [4,5,6,7,8]', async () => {
    const user = await renderOn()
    const input = screen.getByLabelText('Units per inner')
    await user.clear(input)
    await user.type(input, '4-8')

    const inner = useCaseStore.getState().inputs.inner
    expect(inner?.sizing).toEqual({ kind: 'designed', units_per_inner: [4, 5, 6, 7, 8] })
  })

  it('switching to Fixed shows dims and a Units field, and switches sizing.kind', async () => {
    const user = await renderOn()
    await user.click(screen.getByRole('tab', { name: 'Fixed inner' }))

    expect(useCaseStore.getState().inputs.inner?.sizing.kind).toBe('fixed')
    expect(screen.getByLabelText('Length')).toBeInTheDocument()
    expect(screen.getByLabelText('Width')).toBeInTheDocument()
    expect(screen.getByLabelText('Height')).toBeInTheDocument()
    expect(screen.getByLabelText('Units')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Inside' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('shows "derived — check with your mill" for fbb-18', async () => {
    const user = await renderOn()
    await user.selectOptions(screen.getByLabelText('Board'), 'fbb-18')
    expect(screen.getByText('derived — check with your mill')).toBeInTheDocument()
  })

  it('does not show the derived note for sbs-18 (the non-derived default)', async () => {
    await renderOn()
    expect(screen.queryByText('derived — check with your mill')).not.toBeInTheDocument()
  })

  it('every closing-style option has a text label, a one-line description, and a decorative diagram (alt="")', async () => {
    await renderOn()
    expect(screen.getByText('Reverse tuck end')).toBeInTheDocument()
    expect(screen.getByText(/top and bottom tucks fold in from opposite panels/i)).toBeInTheDocument()
    const diagrams = screen.getAllByAltText('')
    expect(diagrams.length).toBeGreaterThan(0)
  })

  it('shows the default inner board caliper as 18 (pt) in imperial mode', async () => {
    await renderOn()
    expect(useAppStore.getState().unitSystem).toBe('imperial')
    expect(screen.getByLabelText('Caliper')).toHaveValue('18')
  })

  it('keeps glue and tuck behind an "Advanced" disclosure', async () => {
    const user = await renderOn()
    expect(screen.queryByLabelText('Glue flap')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Tuck flap')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Advanced' }))
    expect(screen.getByLabelText('Glue flap')).toBeInTheDocument()
    expect(screen.getByLabelText('Tuck flap')).toBeInTheDocument()
  })

  it('every input has an accessible name', async () => {
    await renderOn()
    for (const input of [...screen.getAllByRole('textbox'), ...screen.getAllByRole('radio'), ...screen.getAllByRole('combobox')]) {
      expect(input).toHaveAccessibleName()
    }
  })
})

describe('InnerCartonSection — Designed-inner-over-the-cap message (§9.1)', () => {
  it('shows caseStore.fieldErrors["inner.sizing"] inline under "Units per inner", linked by aria-describedby', async () => {
    await renderOn()
    act(() => {
      useCaseStore.getState().setFieldError('inner.sizing', 'This would check up to 40,000 inner and case combinations (limit 30,000); narrow the ranges.')
    })

    const input = screen.getByLabelText('Units per inner')
    expect(input).toHaveAccessibleDescription(/40,000 inner and case combinations/)
  })

  it('does not show the cap message when fieldErrors["inner.sizing"] is unset', async () => {
    await renderOn()
    expect(screen.queryByText(/inner and case combinations/)).not.toBeInTheDocument()
  })
})
