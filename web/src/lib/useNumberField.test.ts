import { beforeEach, describe, expect, it } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import type { ChangeEvent } from 'react'
import { useAppStore } from '../state/store.ts'
import { useNumberField } from './useNumberField.ts'
import { formatInputLength, parseLength } from './units.ts'

function change(value: string): ChangeEvent<HTMLInputElement> {
  return { target: { value } } as unknown as ChangeEvent<HTMLInputElement>
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

describe('useNumberField', () => {
  it('preserves the raw text while typing, even mid-fraction', () => {
    const { result } = renderHook(() =>
      useNumberField({
        id: 'test-length',
        canonical: 100,
        unitSystem: 'imperial',
        format: formatInputLength,
        parse: parseLength,
        errorMessage: 'bad',
        onValid: () => {},
      }),
    )

    act(() => result.current.onChange(change('16 1/4')))

    expect(result.current.text).toBe('16 1/4')
    expect(useAppStore.getState().fieldErrors['test-length']).toBeUndefined()
  })

  it('reformats to the canonical value on blur', () => {
    const { result } = renderHook(() =>
      useNumberField({
        id: 'test-length',
        canonical: 100,
        unitSystem: 'imperial',
        format: formatInputLength,
        parse: parseLength,
        errorMessage: 'bad',
        onValid: () => {},
      }),
    )

    act(() => result.current.onChange(change('16 1/4')))
    act(() => result.current.onBlur())

    expect(result.current.text).toBe('16.25')
  })

  it('clears a stale error and resyncs text when canonical changes externally', () => {
    const { result, rerender } = renderHook(
      (props: { canonical: number }) =>
        useNumberField({
          id: 'test-length',
          canonical: props.canonical,
          unitSystem: 'imperial',
          format: formatInputLength,
          parse: parseLength,
          errorMessage: 'bad',
          onValid: () => {},
        }),
      { initialProps: { canonical: 100 } },
    )

    act(() => result.current.onChange(change('abc')))
    expect(useAppStore.getState().fieldErrors['test-length']).toBe('bad')

    rerender({ canonical: 200 })

    expect(result.current.text).toBe(formatInputLength(200, 'imperial'))
    expect(useAppStore.getState().fieldErrors['test-length']).toBeUndefined()
  })

  it('maps blank text to a supplied blankValue instead of null when allowNull is set', () => {
    const seen: (number | null)[] = []
    const { result } = renderHook(() =>
      useNumberField({
        id: 'test-overhang',
        canonical: 0,
        unitSystem: 'imperial',
        format: formatInputLength,
        parse: (text, u) => {
          if (text.trim() === '') return null
          return parseLength(text, u)
        },
        allowNull: true,
        blankValue: 0,
        errorMessage: 'bad',
        onValid: (v) => seen.push(v),
      }),
    )

    act(() => result.current.onChange(change('')))
    expect(seen).toEqual([0])
    expect(result.current.text).toBe('')

    act(() => result.current.onBlur())
    expect(result.current.text).toBe('0')
  })
})
