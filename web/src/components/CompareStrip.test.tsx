import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { CompareStrip } from './CompareStrip.tsx'
import { useAppStore } from '../state/store.ts'
import { makeResult, makeSolution } from '../test/factories.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

describe('CompareStrip', () => {
  it('renders nothing when no solutions are selected for compare', () => {
    const { container } = render(<CompareStrip result={makeResult()} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders a card per compared solution with key fields, and View selects it', () => {
    const a = makeSolution({ solution_key: 'a', cases_per_pallet: 10 })
    const b = makeSolution({ solution_key: 'b', cases_per_pallet: 20 })
    useAppStore.setState({ compareKeys: ['a', 'b'] })
    render(<CompareStrip result={makeResult([a, b])} />)

    expect(screen.getByTestId('compare-card-a')).toHaveTextContent('10')
    expect(screen.getByTestId('compare-card-b')).toHaveTextContent('20')

    fireEvent.click(within(screen.getByTestId('compare-card-b')).getByRole('button', { name: 'View' }))
    expect(useAppStore.getState().selectedKey).toBe('b')
  })

  it('clamps a negative (underhanging) overhang dimension to 0 instead of showing it', () => {
    // overhang_mm is signed (spec §5.4): negative means the load sits inside the
    // pallet edge on that side. The display must never show a negative "overhang".
    useAppStore.setState({ unitSystem: 'metric', compareKeys: ['a'] })
    const a = makeSolution({ solution_key: 'a', overhang_mm: { length: -100.6, width: 2 } })
    render(<CompareStrip result={makeResult([a])} />)

    expect(screen.getByTestId('compare-card-a')).toHaveTextContent('2.0 mm')
    expect(screen.getByTestId('compare-card-a')).not.toHaveTextContent('-100.6')
  })

  it('shows 0 when both overhang dimensions are negative', () => {
    useAppStore.setState({ unitSystem: 'metric', compareKeys: ['a'] })
    const a = makeSolution({ solution_key: 'a', overhang_mm: { length: -100.6, width: -2 } })
    render(<CompareStrip result={makeResult([a])} />)

    const overhangDt = within(screen.getByTestId('compare-card-a')).getByText('Max overhang')
    expect(overhangDt.nextElementSibling).toHaveTextContent('0.0 mm')
  })
})
