import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { CandidateCompare } from './CandidateCompare.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeCandidateV3, makeCandidateV3WithInner, makeCaseResultV3 } from '../../test/caseFactories.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

describe('CandidateCompare', () => {
  it('renders nothing when no candidates are selected for compare', () => {
    const { container } = render(<CandidateCompare result={makeCaseResultV3()} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders a card per compared candidate (up to 3) with key fields, and View selects it', () => {
    const a = makeCandidateV3({ candidate_key: 'a', units_per_pallet: 1000 })
    const b = makeCandidateV3({ candidate_key: 'b', units_per_pallet: 2000 })
    const c = makeCandidateV3({ candidate_key: 'c', units_per_pallet: 3000 })
    const d = makeCandidateV3({ candidate_key: 'd', units_per_pallet: 4000 })
    useCaseStore.setState({ compareKeys: ['a', 'b', 'c'] })
    render(<CandidateCompare result={makeCaseResultV3([a, b, c, d])} />)

    expect(screen.getByTestId('candidate-compare-card-a')).toHaveTextContent('1,000')
    expect(screen.getByTestId('candidate-compare-card-b')).toHaveTextContent('2,000')
    expect(screen.getByTestId('candidate-compare-card-c')).toHaveTextContent('3,000')
    expect(screen.queryByTestId('candidate-compare-card-d')).not.toBeInTheDocument()

    fireEvent.click(within(screen.getByTestId('candidate-compare-card-b')).getByRole('button', { name: 'View' }))
    expect(useCaseStore.getState().selectedKey).toBe('b')
  })
})

describe('CandidateCompare — inner fields (brief §W5: "Compare: gains the inner fields.")', () => {
  it('shows the inner fields for a compared candidate that has an inner', () => {
    const withInner = makeCandidateV3WithInner({ candidate_key: 'with-inner' })
    useCaseStore.setState({ compareKeys: ['with-inner'] })
    render(<CandidateCompare result={makeCaseResultV3([withInner])} />)

    const card = screen.getByTestId('candidate-compare-card-with-inner')
    expect(card).toHaveTextContent('Units/inner')
    expect(card).toHaveTextContent('6')
    expect(card).toHaveTextContent('Paperboard/unit')
  })

  it('omits the inner fields for a compared candidate with no inner', () => {
    const noInner = makeCandidateV3({ candidate_key: 'no-inner' })
    useCaseStore.setState({ compareKeys: ['no-inner'] })
    render(<CandidateCompare result={makeCaseResultV3([noInner])} />)

    const card = screen.getByTestId('candidate-compare-card-no-inner')
    expect(card).not.toHaveTextContent('Units/inner')
  })
})
