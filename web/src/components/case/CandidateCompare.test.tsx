import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { CandidateCompare } from './CandidateCompare.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeCandidate, makeCaseResult } from '../../test/caseFactories.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

describe('CandidateCompare', () => {
  it('renders nothing when no candidates are selected for compare', () => {
    const { container } = render(<CandidateCompare result={makeCaseResult()} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders a card per compared candidate (up to 3) with key fields, and View selects it', () => {
    const a = makeCandidate({ candidate_key: 'a', units_per_pallet: 1000 })
    const b = makeCandidate({ candidate_key: 'b', units_per_pallet: 2000 })
    const c = makeCandidate({ candidate_key: 'c', units_per_pallet: 3000 })
    const d = makeCandidate({ candidate_key: 'd', units_per_pallet: 4000 })
    useCaseStore.setState({ compareKeys: ['a', 'b', 'c'] })
    render(<CandidateCompare result={makeCaseResult([a, b, c, d])} />)

    expect(screen.getByTestId('candidate-compare-card-a')).toHaveTextContent('1,000')
    expect(screen.getByTestId('candidate-compare-card-b')).toHaveTextContent('2,000')
    expect(screen.getByTestId('candidate-compare-card-c')).toHaveTextContent('3,000')
    expect(screen.queryByTestId('candidate-compare-card-d')).not.toBeInTheDocument()

    fireEvent.click(within(screen.getByTestId('candidate-compare-card-b')).getByRole('button', { name: 'View' }))
    expect(useCaseStore.getState().selectedKey).toBe('b')
  })
})
