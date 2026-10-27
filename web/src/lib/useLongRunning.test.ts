import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import { useLongRunning } from './useLongRunning.ts'

/**
 * Task W8 (controller ruling R11): the Case Designer's pallet search can legitimately run
 * ~11s to ~135s for very small products, so `useCaseDesign`/`LongSearchNotice` only reassure
 * the user once a request has been genuinely in flight for more than 3s. `useLongRunning` is
 * the generic timer behind that — tested in isolation here, independent of react-query/fetch,
 * so the Case Designer's debounce/abort/cache-key semantics are never in scope for this file.
 */
describe('useLongRunning', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('is false before the 3s threshold elapses while active', () => {
    const { result } = renderHook(() => useLongRunning(true, 'request-1'))

    expect(result.current).toBe(false)
    act(() => {
      vi.advanceTimersByTime(2999)
    })
    expect(result.current).toBe(false)
  })

  it('becomes true once the request has been pending past 3s', () => {
    const { result } = renderHook(() => useLongRunning(true, 'request-1'))

    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(result.current).toBe(true)
  })

  it('is removed once the request resolves (isActive -> false)', () => {
    const { result, rerender } = renderHook(({ isActive }) => useLongRunning(isActive, 'request-1'), {
      initialProps: { isActive: true },
    })

    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(result.current).toBe(true)

    rerender({ isActive: false })
    expect(result.current).toBe(false)
  })

  it('clears and restarts the timer when the resetKey changes mid-flight', () => {
    const { result, rerender } = renderHook(({ key }) => useLongRunning(true, key), {
      initialProps: { key: 'request-1' },
    })

    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(result.current).toBe(true)

    // New inputs supersede the old request before it settled: `isActive` can stay true
    // the whole time (an overlapping fetch), so only the `resetKey` change signals this.
    rerender({ key: 'request-2' })
    expect(result.current).toBe(false)

    act(() => {
      vi.advanceTimersByTime(2999)
    })
    expect(result.current).toBe(false)
    act(() => {
      vi.advanceTimersByTime(1)
    })
    expect(result.current).toBe(true)
  })

  it('stays false when the request errors immediately (never reaches 3s)', () => {
    const { result, rerender } = renderHook(({ isActive }) => useLongRunning(isActive, 'request-1'), {
      initialProps: { isActive: true },
    })

    act(() => {
      vi.advanceTimersByTime(500)
    })
    rerender({ isActive: false })

    act(() => {
      vi.advanceTimersByTime(10000)
    })
    expect(result.current).toBe(false)
  })
})
