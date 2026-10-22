import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SolutionTable } from './SolutionTable.tsx'
import { useAppStore } from '../state/store.ts'
import { makeResult, makeSolution } from '../test/factories.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

describe('SolutionTable — sorting', () => {
  it('sorts by cube % descending on first click, ascending on second', () => {
    const low = makeSolution({ solution_key: 'low', cube_efficiency: 0.3 })
    const mid = makeSolution({ solution_key: 'mid', cube_efficiency: 0.6 })
    const high = makeSolution({ solution_key: 'high', cube_efficiency: 0.9 })
    render(<SolutionTable result={makeResult([low, mid, high])} />)

    const header = screen.getByRole('button', { name: 'Cube %' })
    fireEvent.click(header)
    expect(screen.getAllByRole('row').slice(1).map((r) => within(r).getByTestId('cell-cube_efficiency').textContent)).toEqual([
      '90.0%',
      '60.0%',
      '30.0%',
    ])
    expect(screen.getByRole('columnheader', { name: 'Cube %' })).toHaveAttribute('aria-sort', 'descending')

    fireEvent.click(header)
    expect(screen.getAllByRole('row').slice(1).map((r) => within(r).getByTestId('cell-cube_efficiency').textContent)).toEqual([
      '30.0%',
      '60.0%',
      '90.0%',
    ])
    expect(screen.getByRole('columnheader', { name: 'Cube %' })).toHaveAttribute('aria-sort', 'ascending')
  })
})

describe('SolutionTable — keyboard selection', () => {
  it('ArrowDown moves aria-selected to the next row', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    render(<SolutionTable result={makeResult([a, b])} />)

    const rowA = screen.getByTestId('solution-row-a')
    expect(rowA).toHaveAttribute('aria-selected', 'true')

    fireEvent.keyDown(rowA, { key: 'ArrowDown' })

    expect(screen.getByTestId('solution-row-b')).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('solution-row-a')).toHaveAttribute('aria-selected', 'false')
  })

  it('ArrowUp does not move past the first row', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    render(<SolutionTable result={makeResult([a, b])} />)

    const rowA = screen.getByTestId('solution-row-a')
    fireEvent.keyDown(rowA, { key: 'ArrowUp' })

    expect(screen.getByTestId('solution-row-a')).toHaveAttribute('aria-selected', 'true')
  })
})

describe('SolutionTable — roving tabindex and keyboard focus', () => {
  it('moves DOM focus to the newly selected row on ArrowDown', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    render(<SolutionTable result={makeResult([a, b])} />)

    const rowA = screen.getByTestId('solution-row-a')
    rowA.focus()
    fireEvent.keyDown(rowA, { key: 'ArrowDown' })

    const rowB = screen.getByTestId('solution-row-b')
    expect(document.activeElement).toBe(rowB)
  })

  it('exactly one row has tabIndex 0, and it is the selected row', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    const c = makeSolution({ solution_key: 'c' })
    render(<SolutionTable result={makeResult([a, b, c])} />)

    const rows = screen.getAllByRole('row').slice(1)
    const rovingRows = rows.filter((r) => r.getAttribute('tabindex') === '0')
    expect(rovingRows).toHaveLength(1)
    expect(rovingRows[0]).toBe(screen.getByTestId('solution-row-a'))
    expect(screen.getByTestId('solution-row-b')).toHaveAttribute('tabindex', '-1')
    expect(screen.getByTestId('solution-row-c')).toHaveAttribute('tabindex', '-1')
  })

  it('Home/End move focus and selection to the first/last visible row', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    const c = makeSolution({ solution_key: 'c' })
    render(<SolutionTable result={makeResult([a, b, c])} />)

    const rowB = screen.getByTestId('solution-row-b')
    rowB.focus()
    fireEvent.keyDown(rowB, { key: 'End' })

    const rowC = screen.getByTestId('solution-row-c')
    expect(document.activeElement).toBe(rowC)
    expect(rowC).toHaveAttribute('aria-selected', 'true')
    expect(rowC).toHaveAttribute('tabindex', '0')

    fireEvent.keyDown(rowC, { key: 'Home' })

    const rowA = screen.getByTestId('solution-row-a')
    expect(document.activeElement).toBe(rowA)
    expect(rowA).toHaveAttribute('aria-selected', 'true')
    expect(rowA).toHaveAttribute('tabindex', '0')
  })

  it('keeps roving tabindex on the reselected row after the selected row is filtered out', () => {
    const pin = makeSolution({ solution_key: 'pin', family: 'pinwheel' })
    const col = makeSolution({ solution_key: 'col', family: 'column' })
    render(<SolutionTable result={makeResult([pin, col])} />)
    expect(screen.getByTestId('solution-row-pin')).toHaveAttribute('tabindex', '0')

    fireEvent.click(screen.getByRole('button', { name: 'Column' }))

    expect(screen.getByTestId('solution-row-col')).toHaveAttribute('tabindex', '0')
  })
})

describe('SolutionTable — pattern filter', () => {
  it('hides pinwheel rows when the column chip is selected, and reselects the first visible row', () => {
    const pin = makeSolution({ solution_key: 'pin', family: 'pinwheel' })
    const col = makeSolution({ solution_key: 'col', family: 'column' })
    render(<SolutionTable result={makeResult([pin, col])} />)
    expect(useAppStore.getState().selectedKey).toBe('pin')

    fireEvent.click(screen.getByRole('button', { name: 'Column' }))

    expect(screen.queryByTestId('solution-row-pin')).not.toBeInTheDocument()
    expect(screen.getByTestId('solution-row-col')).toBeInTheDocument()
    expect(useAppStore.getState().selectedKey).toBe('col')
    expect(screen.getByRole('button', { name: 'Column' })).toHaveAttribute('aria-pressed', 'true')
  })
})

describe('SolutionTable — compare checkboxes', () => {
  it('disables the 4th compare checkbox with the limit tooltip', () => {
    const sols = ['a', 'b', 'c', 'd'].map((k) => makeSolution({ solution_key: k }))
    render(<SolutionTable result={makeResult(sols)} />)

    fireEvent.click(screen.getByTestId('compare-a'))
    fireEvent.click(screen.getByTestId('compare-b'))
    fireEvent.click(screen.getByTestId('compare-c'))

    const fourth = screen.getByTestId('compare-d')
    expect(fourth).toBeDisabled()
    expect(fourth).toHaveAttribute('title', 'Compare up to 3 solutions')
    expect(useAppStore.getState().compareKeys).toEqual(['a', 'b', 'c'])
  })

  it('gives two rows that share family+upright but differ only in stack_mode distinct accessible names', () => {
    const column = makeSolution({ solution_key: 'H|column|column', family: 'column', upright: 'H', stack_mode: 'column', cases_per_pallet: 2 })
    const interlock = makeSolution({ solution_key: 'H|column|interlock', family: 'column', upright: 'H', stack_mode: 'interlock', cases_per_pallet: 2 })
    render(<SolutionTable result={makeResult([column, interlock])} />)

    const columnCheckbox = screen.getByRole('checkbox', { name: 'Compare Column, Column, Upright, 2 cases' })
    const interlockCheckbox = screen.getByRole('checkbox', { name: 'Compare Column, Interlock, Upright, 2 cases' })
    expect(columnCheckbox).not.toBe(interlockCheckbox)
  })

  it('Space on a focused compare checkbox toggles it and does not change row selection', async () => {
    const user = userEvent.setup()
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    render(<SolutionTable result={makeResult([a, b])} />)

    expect(useAppStore.getState().selectedKey).toBe('a')

    const checkboxB = screen.getByTestId('compare-b')
    checkboxB.focus()
    await user.keyboard(' ')

    expect(useAppStore.getState().compareKeys).toEqual(['b'])
    expect(useAppStore.getState().selectedKey).toBe('a')
    expect(screen.getByTestId('solution-row-a')).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('solution-row-b')).toHaveAttribute('aria-selected', 'false')
  })
})

describe('SolutionTable — default selection', () => {
  it('selects the first solution when selectedKey is absent', () => {
    const a = makeSolution({ solution_key: 'a' })
    const b = makeSolution({ solution_key: 'b' })
    render(<SolutionTable result={makeResult([a, b])} />)
    expect(useAppStore.getState().selectedKey).toBe('a')
  })
})

describe('SolutionTable — badges', () => {
  it('shows Proven optimal and Search incomplete badges', () => {
    const s = makeSolution({ solution_key: 'a', proven_optimal: true })
    render(<SolutionTable result={makeResult([s], { search_complete: false })} />)
    const row = screen.getByTestId('solution-row-a')
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('Proven optimal')
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('Search incomplete')
  })
})

describe('SolutionTable — zero solutions', () => {
  it('renders nothing when there are no solutions', () => {
    const { container } = render(<SolutionTable result={makeResult([], { infeasible: [{ upright: 'H', reason: 'CASE_TOO_TALL' }] })} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('SolutionTable — isCurrent gating (regression: stale placeholder data driving selection, Critical #2)', () => {
  it('keeps a restored selectedKey while the shown result is placeholder data (isCurrent=false)', () => {
    useAppStore.setState({ selectedKey: 'B' })
    const a = makeSolution({ solution_key: 'A' })
    render(<SolutionTable result={makeResult([a])} isCurrent={false} />)
    expect(useAppStore.getState().selectedKey).toBe('B')
  })

  it('selects the restored key once the current result arrives containing it', () => {
    useAppStore.setState({ selectedKey: 'B' })
    const a = makeSolution({ solution_key: 'A' })
    const b = makeSolution({ solution_key: 'B' })
    const { rerender } = render(<SolutionTable result={makeResult([a])} isCurrent={false} />)
    expect(useAppStore.getState().selectedKey).toBe('B')

    rerender(<SolutionTable result={makeResult([a, b])} isCurrent={true} />)
    expect(useAppStore.getState().selectedKey).toBe('B')
  })

  it('falls back to the first visible row once the current result arrives without the restored key', () => {
    useAppStore.setState({ selectedKey: 'B' })
    const a = makeSolution({ solution_key: 'A' })
    const { rerender } = render(<SolutionTable result={makeResult([a])} isCurrent={false} />)
    expect(useAppStore.getState().selectedKey).toBe('B')

    rerender(<SolutionTable result={makeResult([a])} isCurrent={true} />)
    expect(useAppStore.getState().selectedKey).toBe('A')
  })
})
