import type { UnitSystem } from './schema.ts'

export type { UnitSystem }

const MM_PER_IN = 25.4
const KG_PER_LB = 0.45359237

const PLAIN_NUMBER_RE = /^-?\d+(\.\d+)?$/
const MIXED_FRACTION_RE = /^(-?\d+)[\s-](\d+)\/(\d+)$/
const BARE_FRACTION_RE = /^(-?\d+)\/(\d+)$/

function roundTo(x: number, dp: number): number {
  const factor = 10 ** dp
  return Math.round((x + Number.EPSILON * Math.sign(x || 1)) * factor) / factor
}

export function canonicalMm(x: number): number {
  return roundTo(x, 3)
}

export function canonicalKg(x: number): number {
  return roundTo(x, 8)
}

function trimTrailingZeros(s: string): string {
  if (!s.includes('.')) return s
  return s.replace(/0+$/, '').replace(/\.$/, '')
}

/** Parses an imperial length token (`17.25`, `17 1/4`, `17-1/4`, `1/2`) into inches, or null. */
function parseImperialInches(trimmed: string): number | null {
  const mixed = trimmed.match(MIXED_FRACTION_RE)
  if (mixed) {
    const whole = Number(mixed[1])
    const num = Number(mixed[2])
    const den = Number(mixed[3])
    if (den === 0) return null
    const sign = whole < 0 ? -1 : 1
    return whole + sign * (num / den)
  }
  const bare = trimmed.match(BARE_FRACTION_RE)
  if (bare) {
    const num = Number(bare[1])
    const den = Number(bare[2])
    if (den === 0) return null
    return num / den
  }
  if (PLAIN_NUMBER_RE.test(trimmed)) {
    return Number(trimmed)
  }
  return null
}

/** Parses a length field (mm, canonicalized) for the given unit system. Null on invalid/non-positive input. */
export function parseLength(text: string, u: UnitSystem): number | null {
  const trimmed = text.trim()
  if (trimmed === '') return null

  if (u === 'imperial') {
    const inches = parseImperialInches(trimmed)
    if (inches === null || !Number.isFinite(inches) || inches <= 0) return null
    return canonicalMm(inches * MM_PER_IN)
  }

  if (!PLAIN_NUMBER_RE.test(trimmed)) return null
  const mm = Number(trimmed)
  if (!Number.isFinite(mm) || mm <= 0) return null
  return canonicalMm(mm)
}

/** Parses a weight field (kg, canonicalized) for the given unit system. Null on invalid/non-positive input. */
export function parseWeight(text: string, u: UnitSystem): number | null {
  const trimmed = text.trim()
  if (trimmed === '') return null
  if (!PLAIN_NUMBER_RE.test(trimmed)) return null
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value <= 0) return null
  return canonicalKg(u === 'imperial' ? value * KG_PER_LB : value)
}

/** Like parseLength, but blank input means "no limit" (null) rather than invalid. */
export function parseOptionalLength(text: string, u: UnitSystem): number | null | 'invalid' {
  if (text.trim() === '') return null
  const result = parseLength(text, u)
  return result === null ? 'invalid' : result
}

/** Formats a length for round-tripping into a text input: compact, trimmed, no unit suffix. */
export function formatInputLength(mm: number, u: UnitSystem): string {
  if (u === 'imperial') {
    return trimTrailingZeros((mm / MM_PER_IN).toFixed(2))
  }
  return trimTrailingZeros(mm.toFixed(1))
}

/** Formats a weight for round-tripping into a text input: compact, trimmed, no unit suffix. */
export function formatInputWeight(kg: number, u: UnitSystem): string {
  if (u === 'imperial') {
    return trimTrailingZeros((kg / KG_PER_LB).toFixed(2))
  }
  return trimTrailingZeros(kg.toFixed(3))
}

/** Formats a length for display with a fixed decimal count and unit suffix. */
export function formatLength(mm: number, u: UnitSystem): string {
  if (u === 'imperial') {
    return `${(mm / MM_PER_IN).toFixed(2)} in`
  }
  return `${mm.toFixed(1)} mm`
}

/** Formats a weight for display with a fixed decimal count and unit suffix. */
export function formatWeight(kg: number, u: UnitSystem): string {
  if (u === 'imperial') {
    return `${(kg / KG_PER_LB).toFixed(1)} lb`
  }
  return `${kg.toFixed(1)} kg`
}

/** Formats a 0..1 ratio as a 1-decimal percent string, e.g. "92.6%". */
export function formatPercent(x: number): string {
  return `${(x * 100).toFixed(1)}%`
}

// --- Case Designer units (caliper in, basis weight lb/MSF, ft², oz; spec §8) ----

/** Converts a caliper mm value to inches, rounded to 3 dp for display. */
export function mmToIn3dp(mm: number): number {
  return roundTo(mm / MM_PER_IN, 3)
}

/** Converts a caliper inches value back to mm (exact; no display rounding applied). */
export function inToMm(inches: number): number {
  return inches * MM_PER_IN
}

/** Converts board grammage (g/m²) to basis weight (lb per 1,000 ft², i.e. lb/MSF). */
export function gsmToLbPerMsf(gsm: number): number {
  return gsm / 4.882428
}

/** Converts basis weight (lb/MSF) back to grammage (g/m²). */
export function lbPerMsfToGsm(lbPerMsf: number): number {
  return lbPerMsf * 4.882428
}

/** Converts board area (m²) to ft². */
export function m2ToFt2(m2: number): number {
  return m2 * 10.7639104
}

/** Converts board weight (g) to oz. */
export function gToOz(g: number): number {
  return g / 28.349523125
}

// --- Vehicle units (caliper pt, ft-in; spec §4.2, §9 "Units") -------------

const PT_PER_MM = 0.0254

/** Converts a paperboard caliper pt value to mm (1 pt = 0.0254 mm exactly; no display rounding). */
export function ptToMm(pt: number): number {
  return pt * PT_PER_MM
}

/** Converts a paperboard caliper mm value back to pt (exact; no display rounding applied). */
export function mmToPt(mm: number): number {
  return mm / PT_PER_MM
}

const FT_IN_RE = /^(\d+(?:\.\d+)?)\s*'\s*(\d+(?:\.\d+)?)\s*(?:"|in\.?)?$/i
const IN_ONLY_RE = /^(\d+(?:\.\d+)?)\s*(?:"|in\.?)$/i

/** Formats a length (mm) as feet-and-inches, rounded to the nearest whole inch, e.g. `"52' 6\""`. */
export function formatFtIn(mm: number): string {
  const totalInches = Math.round(mm / MM_PER_IN)
  const feet = Math.trunc(totalInches / 12)
  const inches = totalInches - feet * 12
  return `${feet}' ${inches}"`
}

/** Parses a feet-and-inches length field (mm, canonicalized). Accepts `52' 6"`, `52'6`, `630"`, `630 in`. */
export function parseFtIn(text: string): number | null {
  const trimmed = text.trim()
  if (trimmed === '') return null

  const feetInches = trimmed.match(FT_IN_RE)
  if (feetInches) {
    const feet = Number(feetInches[1])
    const inches = Number(feetInches[2])
    if (!Number.isFinite(feet) || !Number.isFinite(inches)) return null
    return canonicalMm((feet * 12 + inches) * MM_PER_IN)
  }

  const inchesOnly = trimmed.match(IN_ONLY_RE)
  if (inchesOnly) {
    const inches = Number(inchesOnly[1])
    if (!Number.isFinite(inches)) return null
    return canonicalMm(inches * MM_PER_IN)
  }

  return null
}
