import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { Notices } from './Notices.tsx'
import { makeResult } from '../test/factories.ts'
import { ApiError } from '../lib/api.ts'

describe('Notices — hidden by underhang', () => {
  it('shows the count and a button that focuses the underhang input', () => {
    document.body.innerHTML = '<input id="limit-underhang-length" />'
    render(<Notices result={makeResult(undefined, { hidden_by_underhang: 3 })} error={null} />)
    expect(screen.getByText('3 solutions hidden by the underhang limit')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Adjust underhang' }))
    expect(document.activeElement?.id).toBe('limit-underhang-length')
  })
})

describe('Notices — search incomplete', () => {
  it('shows a notice when meta.search_complete is false', () => {
    render(<Notices result={makeResult(undefined, { search_complete: false })} error={null} />)
    expect(screen.getByText('Some patterns hit the search limit, so a better arrangement may exist.')).toBeInTheDocument()
  })
})

describe('Notices — zero solutions', () => {
  it('lists plain-words infeasible reasons', () => {
    render(
      <Notices
        result={makeResult([], {
          infeasible: [
            { upright: 'H', reason: 'CASE_TOO_TALL' },
            { upright: 'W', reason: 'NO_FIT' },
          ],
        })}
        error={null}
      />,
    )
    expect(screen.getByText(/Upright: The case is taller than the space allowed above the pallet\./)).toBeInTheDocument()
    expect(screen.getByText(/On side: The case doesn't fit on the pallet in this orientation/)).toBeInTheDocument()
  })
})

describe('Notices — API error', () => {
  it("shows Couldn't calculate: <message>", () => {
    const error = new ApiError(500, null, 'solver crashed')
    render(<Notices result={undefined} error={error} />)
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: solver crashed")
  })
})
