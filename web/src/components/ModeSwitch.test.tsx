import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ModeSwitch } from './ModeSwitch.tsx'
import { useAppStore } from '../state/store.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

afterEach(() => {
  cleanup()
})

describe('ModeSwitch', () => {
  it('shows Pallet pressed by default and Case design unpressed', () => {
    render(<ModeSwitch />)
    expect(screen.getByRole('button', { name: 'Pallet' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Case design' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('switches the store mode to "case" when "Case design" is clicked', async () => {
    const user = userEvent.setup()
    render(<ModeSwitch />)
    await user.click(screen.getByRole('button', { name: 'Case design' }))
    expect(useAppStore.getState().mode).toBe('case')
    expect(screen.getByRole('button', { name: 'Case design' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Pallet' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('switches back to "pallet" when "Pallet" is clicked', async () => {
    const user = userEvent.setup()
    useAppStore.getState().setMode('case')
    render(<ModeSwitch />)
    await user.click(screen.getByRole('button', { name: 'Pallet' }))
    expect(useAppStore.getState().mode).toBe('pallet')
  })

  it('switches the store mode to "mixed" when "Mixed pallet" is clicked', async () => {
    const user = userEvent.setup()
    render(<ModeSwitch />)
    await user.click(screen.getByRole('button', { name: 'Mixed pallet' }))
    expect(useAppStore.getState().mode).toBe('mixed')
    expect(screen.getByRole('button', { name: 'Mixed pallet' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Pallet' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Case design' })).toHaveAttribute('aria-pressed', 'false')
  })
})
