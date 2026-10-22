import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useAppStore } from '../state/store.ts'
import { useCaseStore } from '../state/caseStore.ts'
import type { Inputs, UnitSystem } from './schema.ts'

export type NumberFieldController = {
  text: string
  onChange: (e: ChangeEvent<HTMLInputElement>) => void
  onBlur: () => void
  error: string | undefined
}

type Outcome = { ok: true; value: number | null } | { ok: false }

export interface UseNumberFieldOptions {
  /** Store field-error key; also the input's DOM id by convention. */
  id: string
  /** Current canonical (store) value, or null for an unset optional field. */
  canonical: number | null
  unitSystem: UnitSystem
  format: (v: number, u: UnitSystem) => string
  parse: (text: string, u: UnitSystem) => number | null | 'invalid'
  /** True for optional fields where a blank/parsed-null result is valid (not an error). */
  allowNull?: boolean
  /**
   * Canonical value substituted for blank text when `allowNull` is true. Default `null`
   * ("no limit" — underhang, max layers). Pass `0` for fields where blank means a zero
   * constraint rather than an unconstrained one (overhang, §4.2).
   */
  blankValue?: number | null
  errorMessage: string
  onValid: (value: number | null) => void
  /** Cross-field zod check re-run whenever committed `inputs` changes; never overrides a local syntax error. */
  crossCheck?: (inputs: Inputs) => string | null
  /**
   * Which store's `fieldErrors` map this field's local syntax/cross-field error lives in.
   * Defaults to `'app'` (slice 1 / Pallet mode, `useAppStore`). Case Designer fields pass
   * `'case'` (`useCaseStore`) so a Case-mode field's transient error state can never flip
   * off slice 1's `useSolve` `enabled` gate (which only reads `useAppStore.fieldErrors`),
   * and vice versa (concerns follow-up, task W4). `crossCheck` is a slice-1-only feature
   * and is never evaluated for `store: 'case'` fields — none currently use it.
   */
  store?: 'app' | 'case'
}

/**
 * Shared text-field controller used by `InputPanel` and `PalletPicker` (§8): tracks raw
 * text, parses on change, reformats only on blur, and resyncs text + the field's stored
 * error whenever the canonical value changes from *outside* the field itself (e.g.
 * selecting a different pallet preset, loading a project, or a unit-system toggle). On
 * resync, a leftover local *syntax* error from the field's previous text is always
 * discarded — the new text is by definition valid, so a stale parse error must not
 * survive the switch, or it can permanently wedge `useSolve`'s `enabled` gate off even
 * though the committed inputs are valid. A `crossCheck` field's error is different: the
 * resync recomputes it against the current committed inputs instead of clearing it,
 * because a unit-system toggle alone (no canonical change for unit-independent fields
 * like limit-max-height/limit-max-weight) must not hide a still-active cross-field
 * violation.
 */
export function useNumberField(opts: UseNumberFieldOptions): NumberFieldController {
  const { id, canonical, unitSystem, format, parse, allowNull = false, blankValue = null, errorMessage, onValid, crossCheck, store = 'app' } = opts
  const inputs = useAppStore((s) => s.inputs)
  const setAppFieldError = useAppStore((s) => s.setFieldError)
  const appFieldErrors = useAppStore((s) => s.fieldErrors)
  const setCaseFieldError = useCaseStore((s) => s.setFieldError)
  const caseFieldErrors = useCaseStore((s) => s.fieldErrors)
  const setFieldError = store === 'case' ? setCaseFieldError : setAppFieldError
  const fieldErrors = store === 'case' ? caseFieldErrors : appFieldErrors
  // crossCheck is a slice-1-only feature (it needs slice 1's `Inputs` shape); never run it
  // for a `store: 'case'` field.
  const runCrossCheck = store === 'case' ? undefined : crossCheck

  const [text, setText] = useState(() => (canonical === null ? '' : format(canonical, unitSystem)))
  const lastCanonicalRef = useRef(canonical)
  const lastUnitRef = useRef(unitSystem)
  const localInvalidRef = useRef(false)
  const lastCrossMsgRef = useRef<string | null>(null)

  useEffect(() => {
    if (canonical !== lastCanonicalRef.current || unitSystem !== lastUnitRef.current) {
      setText(canonical === null ? '' : format(canonical, unitSystem))
      lastCanonicalRef.current = canonical
      lastUnitRef.current = unitSystem
      localInvalidRef.current = false
      // Any external resync (a new canonical value, or a unit-system toggle for a
      // unit-independent field such as limit-max-height/limit-max-weight) only ever
      // discards a stale *local parse* error, since the new text is by definition
      // valid. It must NOT blindly clear a crossCheck field's error: the cross-field
      // violation this field participates in may still be true after the resync (a
      // unit toggle changes no canonical mm/kg value at all). Recompute the
      // cross-check immediately against the current committed inputs and show
      // whatever is actually true, keeping `lastCrossMsgRef` in sync so the other
      // effect below doesn't skip re-applying an identical cached message.
      const msg = runCrossCheck ? runCrossCheck(inputs) : null
      lastCrossMsgRef.current = msg
      setFieldError(id, msg)
    }
  }, [canonical, unitSystem, format, id, setFieldError, runCrossCheck, inputs])

  useEffect(() => {
    if (!runCrossCheck) return
    if (localInvalidRef.current) return
    const msg = runCrossCheck(inputs)
    if (msg !== lastCrossMsgRef.current) {
      lastCrossMsgRef.current = msg
      setFieldError(id, msg)
    }
  }, [inputs, runCrossCheck, id, setFieldError])

  function parseOutcome(raw: string): Outcome {
    const v = parse(raw, unitSystem)
    if (v === 'invalid') return { ok: false }
    if (v === null) {
      if (!allowNull) return { ok: false }
      return { ok: true, value: blankValue }
    }
    return { ok: true, value: v }
  }

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value
    setText(raw)
    const outcome = parseOutcome(raw)
    if (!outcome.ok) {
      localInvalidRef.current = true
      setFieldError(id, errorMessage)
      return
    }
    localInvalidRef.current = false
    lastCanonicalRef.current = outcome.value
    onValid(outcome.value)
    if (!runCrossCheck) setFieldError(id, null)
  }

  function onBlur() {
    const outcome = parseOutcome(text)
    if (outcome.ok) setText(outcome.value === null ? '' : format(outcome.value, unitSystem))
  }

  return { text, onChange, onBlur, error: fieldErrors[id] }
}
