import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { LongSearchNotice } from './LongSearchNotice.tsx'

describe('LongSearchNotice', () => {
  it('renders nothing when show is false', () => {
    const { container } = render(<LongSearchNotice show={false} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders a polite status region with the exact copy when show is true', () => {
    render(<LongSearchNotice show={true} />)
    const notice = screen.getByRole('status')
    expect(notice).toHaveTextContent(
      'Large search — very small products can take a minute or two. You can keep editing; results update when it finishes.',
    )
  })
})
