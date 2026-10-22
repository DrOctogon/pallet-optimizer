import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { UnitToggle } from './UnitToggle.tsx'
import { useAppStore } from '../state/store.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

afterEach(() => {
  cleanup()
})

describe('UnitToggle', () => {
  it('is a segmented control with aria-pressed reflecting the store', async () => {
    const user = userEvent.setup()
    render(<UnitToggle />)
    expect(screen.getByRole('button', { name: 'Imperial' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'false')

    await user.click(screen.getByRole('button', { name: 'Metric' }))
    expect(useAppStore.getState().unitSystem).toBe('metric')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Imperial' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('renders a role=group labelled "Units"', () => {
    render(<UnitToggle />)
    expect(screen.getByRole('group', { name: 'Units' })).toBeInTheDocument()
  })
})
