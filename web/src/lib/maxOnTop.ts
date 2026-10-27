import type { UnitSystem } from './schema.ts'
import { canonicalKg } from './units.ts'

const KG_PER_LB = 0.45359237
const PLAIN_NUMBER_RE = /^-?\d+(\.\d+)?$/

/**
 * Parses the "Max weight on top" field (ruling R14). Unlike `parseWeight` in `units.ts`
 * (which treats `0` as invalid, since a case can never weigh nothing), this field's domain
 * is explicitly `>= 0`: `0` is a distinct, meaningful value ("nothing may be stacked on this
 * SKU"), different from blank/`null` ("no limit"). A valid `0` must never be coerced to
 * `null`.
 *
 * Returns:
 * - `null` for blank input (no limit);
 * - the parsed value in kg (canonicalized, converted from lb when `u === 'imperial'`) for
 *   `0` or any positive number;
 * - `'invalid'` for a negative or non-numeric value.
 */
export function parseMaxLoadOnTop(text: string, u: UnitSystem): number | null | 'invalid' {
  const trimmed = text.trim()
  if (trimmed === '') return null
  if (!PLAIN_NUMBER_RE.test(trimmed)) return 'invalid'
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value < 0) return 'invalid'
  return canonicalKg(u === 'imperial' ? value * KG_PER_LB : value)
}
