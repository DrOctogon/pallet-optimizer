// Pure CSV/TSV parser and writer for the mixed-pallet order grid (spec §8 "Paste and import").
// Standalone: defines its own types, no dependency on mixed*.ts or mixedStore.ts.
import type { UnitSystem } from './schema.ts'
import { canonicalKg, canonicalMm } from './units.ts'

export type { UnitSystem }

/** One of the three case orientations (slice 1 `Upright`). */
export type Upright = 'H' | 'W' | 'L'

/** Canonical (already-converted, already-validated where possible) order row shared by the parser and the writer. */
export interface OrderRow {
  sku: string
  name: string
  lengthMm: number | null
  widthMm: number | null
  heightMm: number | null
  weightKg: number | null
  qty: number | null
  allowedUpright: Upright[]
  maxLoadOnTopKg: number | null
  topOnly: boolean
}

/** The exact text typed or pasted into each cell, so the grid can echo it verbatim. */
export interface RawRow {
  sku: string
  name: string
  length: string
  width: string
  height: string
  weight: string
  qty: string
  orientation: string
  maxWeightOnTop: string
  topOnly: string
}

/** A row parsed from pasted/imported text: canonical values plus the original cell text. */
export interface ParsedRow extends OrderRow {
  raw: RawRow
}

/** One cell-level problem found while parsing. `row` is 1-based and excludes the header. */
export interface CellError {
  row: number
  column: string
  message: string
}

export interface ParseOrderOptions {
  unitSystem: UnitSystem
}

export interface ParseOrderResult {
  rows: ParsedRow[]
  unknownColumns: string[]
  missingColumns: string[]
  /** Header text recognized more than once (R8), e.g. two `qty` columns. Non-empty means the import was stopped before any row was read. */
  duplicateColumns: string[]
  bareUnits: boolean
  errors: CellError[]
}

/** The stop message for a header column recognized twice (R8), e.g. "Column qty appears twice." */
export function duplicateColumnMessage(name: string): string {
  return `Column ${name} appears twice.`
}

const MM_PER_IN = 25.4
const KG_PER_LB = 0.45359237

const SKU_RE = /^[A-Za-z0-9 ._/-]{1,40}$/
const PLAIN_NUMBER_RE = /^\d+(\.\d+)?$/

type Delimiter = ',' | ';' | '\t'

type FieldKey =
  | 'sku'
  | 'name'
  | 'length'
  | 'width'
  | 'height'
  | 'weight'
  | 'qty'
  | 'orientation'
  | 'maxWeightOnTop'
  | 'topOnly'

const REQUIRED_FIELDS: FieldKey[] = ['sku', 'length', 'width', 'height', 'weight', 'qty']

const COLUMN_LABELS: Record<FieldKey, string> = {
  sku: 'SKU',
  name: 'Name',
  length: 'Length',
  width: 'Width',
  height: 'Height',
  weight: 'Weight',
  qty: 'Qty',
  orientation: 'Orientation',
  maxWeightOnTop: 'Max weight on top',
  topOnly: 'Top only',
}

const UPRIGHT_ORDER: Upright[] = ['H', 'W', 'L']

// --- Tokenizing (RFC 4180 with a detected delimiter; BOM and CRLF/LF handled before/within) ----

function detectDelimiter(headerLine: string): Delimiter {
  if (headerLine.includes('\t')) return '\t'
  if (headerLine.includes(';')) return ';'
  return ','
}

function delimiterLabel(delimiter: Delimiter): string {
  if (delimiter === '\t') return 'tab'
  if (delimiter === ';') return ';'
  return 'comma'
}

/** Splits delimited text into records of fields, honouring quotes (with doubled "" as a literal quote) and CRLF/LF/CR line endings. */
function tokenize(text: string, delimiter: Delimiter): string[][] {
  const records: string[][] = []
  let field = ''
  let record: string[] = []
  let inQuotes = false
  let i = 0
  const n = text.length

  while (i < n) {
    const c = text[i]
    if (inQuotes) {
      if (c === '"') {
        if (text[i + 1] === '"') {
          field += '"'
          i += 2
          continue
        }
        inQuotes = false
        i += 1
        continue
      }
      field += c
      i += 1
      continue
    }
    if (c === '"') {
      inQuotes = true
      i += 1
      continue
    }
    if (c === delimiter) {
      record.push(field)
      field = ''
      i += 1
      continue
    }
    if (c === '\r' || c === '\n') {
      record.push(field)
      records.push(record)
      field = ''
      record = []
      i += 1
      if (c === '\r' && text[i] === '\n') i += 1
      continue
    }
    field += c
    i += 1
  }
  if (field !== '' || record.length > 0) {
    record.push(field)
    records.push(record)
  }
  return records
}

function isBlankRecord(record: string[]): boolean {
  return record.every((f) => f.trim() === '')
}

// --- Header matching ------------------------------------------------------

type UnitSuffix = 'mm' | 'in' | 'kg' | 'lb' | null

interface HeaderField {
  index: number
  suffix: UnitSuffix
}

interface HeaderMap {
  byField: Map<FieldKey, HeaderField>
  unknownColumns: string[]
  duplicateColumns: string[]
  bareUnits: boolean
}

function matchHeaders(header: string[]): HeaderMap {
  const byField = new Map<FieldKey, HeaderField>()
  const unknownColumns: string[] = []
  const duplicateColumns: string[] = []
  let bareUnits = false

  const lengthRe = /^(length|width|height)(?:_(mm|in))?$/
  const weightRe = /^(weight|max_weight_on_top)(?:_(kg|lb))?$/

  // A header recognized a second time (R8) stops the import instead of silently
  // overwriting the first column's data.
  const claim = (key: FieldKey, name: string, index: number, suffix: UnitSuffix) => {
    if (byField.has(key)) {
      duplicateColumns.push(name)
      return
    }
    byField.set(key, { index, suffix })
  }

  header.forEach((rawHeader, index) => {
    const h = rawHeader.trim().toLowerCase()
    if (h === 'sku') {
      claim('sku', 'sku', index, null)
      return
    }
    if (h === 'name') {
      claim('name', 'name', index, null)
      return
    }
    if (h === 'qty') {
      claim('qty', 'qty', index, null)
      return
    }
    if (h === 'orientation') {
      claim('orientation', 'orientation', index, null)
      return
    }
    if (h === 'top_only') {
      claim('topOnly', 'top_only', index, null)
      return
    }
    const lengthMatch = h.match(lengthRe)
    if (lengthMatch) {
      const suffix = (lengthMatch[2] as UnitSuffix) ?? null
      if (!suffix) bareUnits = true
      claim(lengthMatch[1] as FieldKey, lengthMatch[1], index, suffix)
      return
    }
    const weightMatch = h.match(weightRe)
    if (weightMatch) {
      const suffix = (weightMatch[2] as UnitSuffix) ?? null
      if (!suffix) bareUnits = true
      const key: FieldKey = weightMatch[1] === 'weight' ? 'weight' : 'maxWeightOnTop'
      claim(key, weightMatch[1], index, suffix)
      return
    }
    unknownColumns.push(rawHeader.trim())
  })

  return { byField, unknownColumns, duplicateColumns, bareUnits }
}

// --- Numeric cell parsing (spec §8 decimal rules) -------------------------

/** Normalizes a numeric cell to a `.`-decimal string, or rejects it per the delimiter's decimal convention. */
function normalizeNumber(raw: string, delimiter: Delimiter): { ok: true; text: string } | { ok: false } {
  const s = raw.trim()
  if (s === '') return { ok: false }
  const dots = (s.match(/\./g) ?? []).length
  const commas = (s.match(/,/g) ?? []).length

  if (delimiter === ',') {
    // Comma is the field delimiter here, so a numeric cell may never contain one; `.` is the only decimal mark.
    if (commas > 0) return { ok: false }
    if (dots > 1) return { ok: false }
    return PLAIN_NUMBER_RE.test(s) ? { ok: true, text: s } : { ok: false }
  }

  // `;` or tab delimiter: either `.` or `,` may be the decimal mark, never both, never repeated (thousands separators).
  if (dots > 0 && commas > 0) return { ok: false }
  if (dots > 1 || commas > 1) return { ok: false }
  const normalized = commas === 1 ? s.replace(',', '.') : s
  return PLAIN_NUMBER_RE.test(normalized) ? { ok: true, text: normalized } : { ok: false }
}

const MIXED_SEPARATOR_MESSAGE = 'Use a plain number like 12.5'

function parseLengthCell(
  raw: string,
  suffix: UnitSuffix,
  delimiter: Delimiter,
  unitSystem: UnitSystem,
): { ok: true; value: number } | { ok: false; message: string } {
  const trimmed = raw.trim()
  if (trimmed === '') return { ok: false, message: 'This field is required' }
  const norm = normalizeNumber(trimmed, delimiter)
  if (!norm.ok) return { ok: false, message: MIXED_SEPARATOR_MESSAGE }
  const n = Number(norm.text)
  const imperial = suffix === 'in' || (suffix === null && unitSystem === 'imperial')
  const mm = canonicalMm(imperial ? n * MM_PER_IN : n)
  if (mm < 1 || mm > 20000) return { ok: false, message: 'Must be between 1 and 20,000 mm' }
  return { ok: true, value: mm }
}

function parseWeightCell(
  raw: string,
  suffix: UnitSuffix,
  delimiter: Delimiter,
  unitSystem: UnitSystem,
  bounds: { min: number; minInclusive: boolean; max?: number },
): { ok: true; value: number } | { ok: false; message: string } {
  const trimmed = raw.trim()
  if (trimmed === '') return { ok: false, message: 'This field is required' }
  const norm = normalizeNumber(trimmed, delimiter)
  if (!norm.ok) return { ok: false, message: MIXED_SEPARATOR_MESSAGE }
  const n = Number(norm.text)
  const imperial = suffix === 'lb' || (suffix === null && unitSystem === 'imperial')
  const kg = canonicalKg(imperial ? n * KG_PER_LB : n)
  if (bounds.minInclusive ? kg < bounds.min : kg <= bounds.min) {
    return { ok: false, message: `Must be greater than ${bounds.minInclusive ? 'or equal to ' : ''}${bounds.min} kg` }
  }
  if (bounds.max !== undefined && kg > bounds.max) {
    return { ok: false, message: `Must be at most ${bounds.max} kg` }
  }
  return { ok: true, value: kg }
}

function parseOptionalWeightCell(
  raw: string,
  suffix: UnitSuffix,
  delimiter: Delimiter,
  unitSystem: UnitSystem,
): { ok: true; value: number | null } | { ok: false; message: string } {
  if (raw.trim() === '') return { ok: true, value: null }
  const result = parseWeightCell(raw, suffix, delimiter, unitSystem, { min: 0, minInclusive: true })
  return result.ok ? { ok: true, value: result.value } : result
}

function parseQtyCell(raw: string, delimiter: Delimiter): { ok: true; value: number } | { ok: false; message: string } {
  const trimmed = raw.trim()
  if (trimmed === '') return { ok: false, message: 'This field is required' }
  const norm = normalizeNumber(trimmed, delimiter)
  if (!norm.ok || norm.text.includes('.')) return { ok: false, message: 'Use a whole number like 48' }
  const n = Number(norm.text)
  if (n < 1 || n > 20000) return { ok: false, message: 'Must be between 1 and 20,000' }
  return { ok: true, value: n }
}

// --- Orientation and top_only cells ----------------------------------------

function parseOrientationCell(raw: string): { ok: true; value: Upright[] } | { ok: false; message: string } {
  const trimmed = raw.trim()
  if (trimmed === '') return { ok: true, value: ['H'] }
  const lower = trimmed.toLowerCase()
  if (lower === 'this side up' || lower === 'h') return { ok: true, value: ['H'] }
  if (lower === 'any' || lower === 'any side up' || lower === 'hwl') return { ok: true, value: ['H', 'W', 'L'] }

  const tokens = trimmed
    .split(/[\s,]+/)
    .map((t) => t.trim())
    .filter((t) => t.length > 0)
  const seen = new Set<Upright>()
  const result: Upright[] = []
  for (const token of tokens) {
    const t = token.toUpperCase()
    if (t !== 'H' && t !== 'W' && t !== 'L') {
      return { ok: false, message: `"${token}" is not a valid orientation (use H, W, L, this side up, or any)` }
    }
    if (!seen.has(t)) {
      seen.add(t)
      result.push(t)
    }
  }
  if (result.length === 0) return { ok: false, message: 'Orientation is not recognized' }
  return { ok: true, value: result }
}

const TOP_ONLY_TRUE = new Set(['yes', 'true', '1', 'y', 'x'])
const TOP_ONLY_FALSE = new Set(['no', 'false', '0', 'n'])

function parseTopOnlyCell(raw: string): { ok: true; value: boolean } | { ok: false; message: string } {
  const trimmed = raw.trim().toLowerCase()
  if (trimmed === '') return { ok: true, value: false }
  if (TOP_ONLY_TRUE.has(trimmed)) return { ok: true, value: true }
  if (TOP_ONLY_FALSE.has(trimmed)) return { ok: true, value: false }
  return { ok: false, message: `"${raw.trim()}" is not a valid Top only value (use yes/no)` }
}

// --- Row parsing ------------------------------------------------------------

function parseDataRow(
  record: string[],
  headerMap: HeaderMap,
  rowNum: number,
  delimiter: Delimiter,
  unitSystem: UnitSystem,
): { row: ParsedRow; errors: CellError[] } {
  const errors: CellError[] = []
  const getRaw = (key: FieldKey): string => {
    const f = headerMap.byField.get(key)
    return f ? record[f.index] ?? '' : ''
  }
  const suffixOf = (key: FieldKey): UnitSuffix => headerMap.byField.get(key)?.suffix ?? null
  const fail = (key: FieldKey, message: string) => errors.push({ row: rowNum, column: COLUMN_LABELS[key], message })

  const skuRaw = getRaw('sku')
  const nameRaw = getRaw('name')
  const lengthRaw = getRaw('length')
  const widthRaw = getRaw('width')
  const heightRaw = getRaw('height')
  const weightRaw = getRaw('weight')
  const qtyRaw = getRaw('qty')
  const orientationRaw = getRaw('orientation')
  const maxTopRaw = getRaw('maxWeightOnTop')
  const topOnlyRaw = getRaw('topOnly')

  const sku = skuRaw.trim()
  if (sku === '') {
    fail('sku', 'SKU is required')
  } else if (!SKU_RE.test(sku)) {
    fail('sku', 'SKU must be 1-40 characters using letters, numbers, spaces, or . _ / -')
  }

  const name = nameRaw.trim()
  if (name.length > 80) fail('name', 'Name must be 80 characters or fewer')

  const lengthResult = parseLengthCell(lengthRaw, suffixOf('length'), delimiter, unitSystem)
  if (!lengthResult.ok) fail('length', lengthResult.message)
  const widthResult = parseLengthCell(widthRaw, suffixOf('width'), delimiter, unitSystem)
  if (!widthResult.ok) fail('width', widthResult.message)
  const heightResult = parseLengthCell(heightRaw, suffixOf('height'), delimiter, unitSystem)
  if (!heightResult.ok) fail('height', heightResult.message)
  const weightResult = parseWeightCell(weightRaw, suffixOf('weight'), delimiter, unitSystem, {
    min: 0,
    minInclusive: false,
    max: 10000,
  })
  if (!weightResult.ok) fail('weight', weightResult.message)
  const qtyResult = parseQtyCell(qtyRaw, delimiter)
  if (!qtyResult.ok) fail('qty', qtyResult.message)
  const maxTopResult = parseOptionalWeightCell(maxTopRaw, suffixOf('maxWeightOnTop'), delimiter, unitSystem)
  if (!maxTopResult.ok) fail('maxWeightOnTop', maxTopResult.message)
  const orientationResult = parseOrientationCell(orientationRaw)
  if (!orientationResult.ok) fail('orientation', orientationResult.message)
  const topOnlyResult = parseTopOnlyCell(topOnlyRaw)
  if (!topOnlyResult.ok) fail('topOnly', topOnlyResult.message)

  const row: ParsedRow = {
    sku,
    name,
    lengthMm: lengthResult.ok ? lengthResult.value : null,
    widthMm: widthResult.ok ? widthResult.value : null,
    heightMm: heightResult.ok ? heightResult.value : null,
    weightKg: weightResult.ok ? weightResult.value : null,
    qty: qtyResult.ok ? qtyResult.value : null,
    allowedUpright: orientationResult.ok ? orientationResult.value : ['H'],
    maxLoadOnTopKg: maxTopResult.ok ? maxTopResult.value : null,
    topOnly: topOnlyResult.ok ? topOnlyResult.value : false,
    raw: {
      sku: skuRaw,
      name: nameRaw,
      length: lengthRaw,
      width: widthRaw,
      height: heightRaw,
      weight: weightRaw,
      qty: qtyRaw,
      orientation: orientationRaw,
      maxWeightOnTop: maxTopRaw,
      topOnly: topOnlyRaw,
    },
  }
  return { row, errors }
}

// --- Public parser -----------------------------------------------------------

/**
 * Parses pasted or imported order text (spec §8 "Paste and import"). Pure, no DOM.
 * Numeric fields come back canonical (mm, kg); `missingColumns` non-empty means the
 * import was stopped before any row was read.
 */
export function parseOrderText(text: string, options: ParseOrderOptions): ParseOrderResult {
  const stripped = text.startsWith('\uFEFF') ? text.slice(1) : text
  if (stripped.trim() === '') {
    return { rows: [], unknownColumns: [], missingColumns: [...REQUIRED_FIELDS], duplicateColumns: [], bareUnits: false, errors: [] }
  }

  const firstLineEnd = stripped.search(/\r\n|\r|\n/)
  const firstLine = firstLineEnd === -1 ? stripped : stripped.slice(0, firstLineEnd)
  const delimiter = detectDelimiter(firstLine)
  const records = tokenize(stripped, delimiter)
  if (records.length === 0) {
    return { rows: [], unknownColumns: [], missingColumns: [...REQUIRED_FIELDS], duplicateColumns: [], bareUnits: false, errors: [] }
  }

  const header = records[0]
  const headerMap = matchHeaders(header)
  if (headerMap.duplicateColumns.length > 0) {
    return {
      rows: [],
      unknownColumns: headerMap.unknownColumns,
      missingColumns: [],
      duplicateColumns: headerMap.duplicateColumns,
      bareUnits: false,
      errors: [],
    }
  }
  const missingColumns = REQUIRED_FIELDS.filter((f) => !headerMap.byField.has(f))
  if (missingColumns.length > 0) {
    return { rows: [], unknownColumns: headerMap.unknownColumns, missingColumns, duplicateColumns: [], bareUnits: false, errors: [] }
  }

  const dataRecords = records.slice(1)
  while (dataRecords.length > 0 && isBlankRecord(dataRecords[dataRecords.length - 1])) {
    dataRecords.pop()
  }

  const rows: ParsedRow[] = []
  const errors: CellError[] = []
  dataRecords.forEach((record, idx) => {
    const rowNum = idx + 1
    if (isBlankRecord(record)) return
    if (record.length !== header.length) {
      errors.push({
        row: rowNum,
        column: 'row',
        message: `This row has ${record.length} columns but the header has ${header.length} — check for an unquoted ${delimiterLabel(delimiter)} inside a value.`,
      })
      return
    }
    const { row, errors: rowErrors } = parseDataRow(record, headerMap, rowNum, delimiter, options.unitSystem)
    rows.push(row)
    errors.push(...rowErrors)
  })

  return {
    rows,
    unknownColumns: headerMap.unknownColumns,
    missingColumns: [],
    duplicateColumns: [],
    bareUnits: headerMap.bareUnits,
    errors,
  }
}

function trimTrailingZeros(s: string): string {
  if (!s.includes('.')) return s
  return s.replace(/0+$/, '').replace(/\.$/, '')
}

// --- Writer and template ----------------------------------------------------

/**
 * Writes a length at full canonical precision (mm already quantized to 3 dp by
 * `canonicalMm`; the imperial text is rounded to 6 dp so the kept µm is well under
 * 1 µm of error — R7), not the grid's display formatter.
 */
function formatCanonicalLength(mm: number, unitSystem: UnitSystem): string {
  if (unitSystem === 'imperial') {
    return trimTrailingZeros((mm / MM_PER_IN).toFixed(6))
  }
  return trimTrailingZeros(mm.toFixed(3))
}

/**
 * Writes a weight at full canonical precision (kg to 6 dp; imperial lb to 8 dp,
 * matching `canonicalKg`'s own rounding — R7), not the grid's display formatter.
 */
function formatCanonicalWeight(kg: number, unitSystem: UnitSystem): string {
  if (unitSystem === 'imperial') {
    return trimTrailingZeros((kg / KG_PER_LB).toFixed(8))
  }
  return trimTrailingZeros(kg.toFixed(6))
}

function csvField(value: string): string {
  if (/[",\r\n]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`
  }
  return value
}

function csvEncodeRow(fields: string[]): string {
  return fields.map(csvField).join(',')
}

function encodeOrientation(allowedUpright: Upright[]): string {
  const set = new Set(allowedUpright)
  if (set.size === 1 && set.has('H')) return 'H'
  if (set.size === 3) return 'HWL'
  return UPRIGHT_ORDER.filter((u) => set.has(u)).join(',')
}

function buildHeaderRow(unitSystem: UnitSystem): string[] {
  const lenSuffix = unitSystem === 'imperial' ? 'in' : 'mm'
  const wtSuffix = unitSystem === 'imperial' ? 'lb' : 'kg'
  return [
    'sku',
    'name',
    `length_${lenSuffix}`,
    `width_${lenSuffix}`,
    `height_${lenSuffix}`,
    `weight_${wtSuffix}`,
    'qty',
    'orientation',
    `max_weight_on_top_${wtSuffix}`,
    'top_only',
  ]
}

function buildDataFields(row: OrderRow, unitSystem: UnitSystem): string[] {
  return [
    row.sku,
    row.name,
    row.lengthMm !== null ? formatCanonicalLength(row.lengthMm, unitSystem) : '',
    row.widthMm !== null ? formatCanonicalLength(row.widthMm, unitSystem) : '',
    row.heightMm !== null ? formatCanonicalLength(row.heightMm, unitSystem) : '',
    row.weightKg !== null ? formatCanonicalWeight(row.weightKg, unitSystem) : '',
    row.qty !== null ? String(row.qty) : '',
    encodeOrientation(row.allowedUpright),
    row.maxLoadOnTopKg !== null ? formatCanonicalWeight(row.maxLoadOnTopKg, unitSystem) : '',
    row.topOnly ? 'yes' : 'no',
  ]
}

/** Writes rows in the app's own explicit-unit, BOM/CRLF, RFC 4180 format so the app's own files always round-trip. */
export function writeOrderCsv(rows: OrderRow[], unitSystem: UnitSystem): string {
  const lines = [buildHeaderRow(unitSystem), ...rows.map((row) => buildDataFields(row, unitSystem))]
  return `\uFEFF${lines.map(csvEncodeRow).join('\r\n')}\r\n`
}

/** The "Download template" file: explicit-unit headers plus two sample rows in the given unit system. */
export function templateCsv(unitSystem: UnitSystem): string {
  const rows: OrderRow[] =
    unitSystem === 'imperial'
      ? [
          {
            sku: 'SKU-001',
            name: 'Standard case',
            lengthMm: 304.8,
            widthMm: 203.2,
            heightMm: 152.4,
            weightKg: 4.5359237,
            qty: 48,
            allowedUpright: ['H'],
            maxLoadOnTopKg: null,
            topOnly: false,
          },
          {
            sku: 'SKU-002',
            name: 'Fragile, stackable',
            lengthMm: 254,
            widthMm: 254,
            heightMm: 101.6,
            weightKg: 11.33980925,
            qty: 24,
            allowedUpright: ['H', 'W', 'L'],
            maxLoadOnTopKg: 11.33980925,
            topOnly: true,
          },
        ]
      : [
          {
            sku: 'SKU-001',
            name: 'Standard case',
            lengthMm: 300,
            widthMm: 200,
            heightMm: 150,
            weightKg: 12.5,
            qty: 48,
            allowedUpright: ['H'],
            maxLoadOnTopKg: null,
            topOnly: false,
          },
          {
            sku: 'SKU-002',
            name: 'Fragile, stackable',
            lengthMm: 250,
            widthMm: 250,
            heightMm: 100,
            weightKg: 5,
            qty: 24,
            allowedUpright: ['H', 'W', 'L'],
            maxLoadOnTopKg: 25,
            topOnly: true,
          },
        ]
  return writeOrderCsv(rows, unitSystem)
}
