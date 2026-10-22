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
})
