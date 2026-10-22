/** Result of parsing a Search sizing count field (spec §4.1/§4.4; UI accepts `12`, `6-24`, `6, 12, 24`). */
export type ParseCountsResult = { ok: true; counts: number[] } | { ok: false; message: string }

const MIN_COUNT = 1
const MAX_COUNT = 500
const MAX_ENTRIES = 60

const RANGE_RE = /^(\d+)\s*-\s*(\d+)$/
const PLAIN_INT_RE = /^\d+$/

/**
 * Parses a Search count field into the distinct, sorted counts it names.
 * Accepts a comma-separated mix of plain integers (`12`) and low-high ranges (`6-24`), expanding
 * ranges inclusively and deduping. Enforces the §4.4 bounds: 1 ≤ count ≤ 500, at most 60 entries.
 */
export function parseCounts(text: string): ParseCountsResult {
  const tokens = text
    .split(',')
    .map((t) => t.trim())
    .filter((t) => t.length > 0)

  if (tokens.length === 0) {
    return { ok: false, message: 'Enter at least one count' }
  }

  const values: number[] = []
  for (const token of tokens) {
    const range = token.match(RANGE_RE)
    if (range) {
      const low = Number(range[1])
      const high = Number(range[2])
      if (high < low) {
        return { ok: false, message: 'Range must go low to high' }
      }
      for (let n = low; n <= high; n++) values.push(n)
      continue
    }
    if (!PLAIN_INT_RE.test(token)) {
      return { ok: false, message: `"${token}" is not a valid count` }
    }
    values.push(Number(token))
  }

  for (const value of values) {
    if (value < MIN_COUNT || value > MAX_COUNT) {
      return { ok: false, message: `Counts must be between ${MIN_COUNT} and ${MAX_COUNT}` }
    }
  }

  const distinct = Array.from(new Set(values)).sort((a, b) => a - b)
  if (distinct.length > MAX_ENTRIES) {
    return { ok: false, message: `At most ${MAX_ENTRIES} counts` }
  }

  return { ok: true, counts: distinct }
}
