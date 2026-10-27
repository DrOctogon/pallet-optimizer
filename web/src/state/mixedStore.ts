import { create } from 'zustand'
import { newMixedPalletInputs } from '../lib/mixedDefaults.ts'
import { mixedPalletInputsSchema } from '../lib/mixedSchema.ts'
import type { MixedConstraints, MixedPallet, MixedPalletInputs, MixedSku } from '../lib/mixedSchema.ts'
import type { Upright, UnitSystem } from '../lib/schema.ts'
import { formatInputLength, formatInputWeight } from '../lib/units.ts'

const MAX_ROWS = 150

/** A numeric grid cell: the raw text as typed (unit-system-dependent) plus its parsed, canonical
 * mm/kg value — `null` while blank or invalid (blank is also "no limit" for optional cells, the
 * grid distinguishes the two via its own required-field rules, §8 "validate on blur"). */
export type NumericCell = { raw: string; value: number | null }

/** One order-grid row (§8): UI strings per cell plus their parsed canonical values, matching the
 * eventual `MixedSku` 1:1 except for the `id` React key and `name`/`sku_id`, which stay plain
 * editable strings (no separate raw/parsed split — there's nothing to parse). */
export type OrderRow = {
  id: string
  sku_id: string
  name: string
  length: NumericCell
  width: NumericCell
  height: NumericCell
  weight: NumericCell
  qty: NumericCell
  allowed_upright: Upright[]
  max_load_on_top: NumericCell
  top_only: boolean
}

function newRowId(): string {
  return crypto.randomUUID()
}

/** A blank row for "Add row" (§8): empty cells, no parsed value, upright H, not top-only. */
function blankRow(): OrderRow {
  return {
    id: newRowId(),
    sku_id: '',
    name: '',
    length: { raw: '', value: null },
    width: { raw: '', value: null },
    height: { raw: '', value: null },
    weight: { raw: '', value: null },
    qty: { raw: '', value: null },
    allowed_upright: ['H'],
    max_load_on_top: { raw: '', value: null },
    top_only: false,
  }
}

/** A row from a wire `MixedSku`, formatted for display in `unit` (lib/units.ts, seams §3.6). */
function skuToRow(sku: MixedSku, unit: UnitSystem): OrderRow {
  return {
    id: newRowId(),
    sku_id: sku.sku_id,
    name: sku.name ?? '',
    length: { raw: formatInputLength(sku.length_mm, unit), value: sku.length_mm },
    width: { raw: formatInputLength(sku.width_mm, unit), value: sku.width_mm },
    height: { raw: formatInputLength(sku.height_mm, unit), value: sku.height_mm },
    weight: { raw: formatInputWeight(sku.weight_kg, unit), value: sku.weight_kg },
    qty: { raw: String(sku.qty), value: sku.qty },
    allowed_upright: sku.allowed_upright,
    max_load_on_top:
      sku.max_load_on_top_kg === null
        ? { raw: '', value: null }
        : { raw: formatInputWeight(sku.max_load_on_top_kg, unit), value: sku.max_load_on_top_kg },
    top_only: sku.top_only,
  }
}

type MixedState = {
  rows: OrderRow[]
  // `pallet`/`constraints` are always canonical mm/kg (like `MixedPalletInputs`'s own shape),
  // independent of whichever unit system the grid is currently displaying (mirrors `store.ts`'s
  // `inputs`/`caseStore.ts`'s `inputs`, both canonical regardless of `unitSystem`).
  pallet: MixedPallet
  constraints: MixedConstraints
  // Share v4's `view: {selected_build, visible_layers}` (spec §7) lives here, not in the 3D
  // viewer's local state, so TopBar/share (W6) can read and restore it.
  selectedBuildId: string | null
  visibleLayers: number
  fieldErrors: Record<string, string>
  // Appended by task W5 (results panel): the build list's "select layer + top view" action
  // (spec §8 "Build list": "it sets the layer slider to that layer and shows it from above
  // with the layers above it hidden") needs a top-down camera flag alongside `visibleLayers`;
  // `MixedViewer3D`'s own `topView` prop (W4) is fed from this field by W6's integration.
  topView: boolean
}

type MixedActions = {
  setRows: (rows: OrderRow[]) => void
  addRow: () => void
  removeRow: (id: string) => void
  duplicateRow: (id: string) => void
  updateRow: (id: string, patch: Partial<OrderRow>) => void
  setPallet: (pallet: MixedPallet) => void
  setConstraints: (constraints: MixedConstraints) => void
  setSelectedBuildId: (id: string | null) => void
  setVisibleLayers: (n: number) => void
  setFieldError: (path: string, msg: string | null) => void
  setTopView: (v: boolean) => void
  /** Appended by task W5: a build-list layer line's click (spec §8) — sets the layer slider to
   * show exactly `layerIndex + 1` layers from the deck up and switches to the top-down camera. */
  selectLayerTopView: (layerIndex: number) => void
  reset: (unit: UnitSystem) => void
  /** Assembles the current rows/pallet/constraints into a `MixedPalletInputs`, or a list of
   * human-readable blockers: per-row required-field gaps first (so an incomplete grid never
   * reaches the schema), then the full `mixedPalletInputsSchema` cross-field checks (duplicate
   * sku_id, over-cap, pallet/constraints ordering) on the assembled candidate. */
  toInputs: () => MixedPalletInputs | { errors: string[] }
}

export type MixedStoreState = MixedState & MixedActions

/** Fresh mixed-pallet order state: the three criterion 11 rows (X, Y, T), the starter pallet and
 * constraints (`mixedDefaults.ts`), no build selected, one visible layer (mirrors
 * `Viewer3D.tsx`'s `solution?.layers ?? 1` fallback until a real build's layer count is known). */
function freshMixedState(unit: UnitSystem): MixedState {
  const inputs = newMixedPalletInputs(unit)
  return {
    rows: inputs.skus.map((sku) => skuToRow(sku, unit)),
    pallet: { ...inputs.pallet },
    constraints: { ...inputs.constraints },
    selectedBuildId: null,
    visibleLayers: 1,
    fieldErrors: {},
    topView: false,
  }
}

/** One row's blocking problems for `toInputs()`, labelled by 1-based row number and sku_id (once known). */
function rowErrors(row: OrderRow, index: number): string[] {
  const label = row.sku_id.trim() !== '' ? row.sku_id.trim() : `row ${index + 1}`
  const errs: string[] = []
  if (row.sku_id.trim() === '') errs.push(`Row ${index + 1}: SKU is required`)
  if (row.length.value === null) errs.push(`Row ${index + 1} (${label}): length is required`)
  if (row.width.value === null) errs.push(`Row ${index + 1} (${label}): width is required`)
  if (row.height.value === null) errs.push(`Row ${index + 1} (${label}): height is required`)
  if (row.weight.value === null) errs.push(`Row ${index + 1} (${label}): weight is required`)
  if (row.qty.value === null) errs.push(`Row ${index + 1} (${label}): qty is required`)
  return errs
}

export const useMixedStore = create<MixedStoreState>()((set, get) => ({
  ...freshMixedState('imperial'),

  setRows: (rows) => set({ rows }),

  addRow: () => {
    const current = get().rows
    if (current.length >= MAX_ROWS) return
    set({ rows: [...current, blankRow()] })
  },

  removeRow: (id) => set((s) => ({ rows: s.rows.filter((r) => r.id !== id) })),

  duplicateRow: (id) => {
    const current = get().rows
    if (current.length >= MAX_ROWS) return
    const idx = current.findIndex((r) => r.id === id)
    if (idx === -1) return
    const clone: OrderRow = { ...current[idx]!, id: newRowId() }
    set({ rows: [...current.slice(0, idx + 1), clone, ...current.slice(idx + 1)] })
  },

  updateRow: (id, patch) => set((s) => ({ rows: s.rows.map((r) => (r.id === id ? { ...r, ...patch } : r)) })),

  setPallet: (pallet) => set({ pallet }),

  setConstraints: (constraints) => set({ constraints }),

  setSelectedBuildId: (id) => set({ selectedBuildId: id }),

  setVisibleLayers: (n) => set({ visibleLayers: n }),

  setTopView: (v) => set({ topView: v }),

  selectLayerTopView: (layerIndex) => set({ visibleLayers: layerIndex + 1, topView: true }),

  setFieldError: (path, msg) => {
    const next = { ...get().fieldErrors }
    if (msg === null) delete next[path]
    else next[path] = msg
    set({ fieldErrors: next })
  },

  reset: (unit) => set(freshMixedState(unit)),

  toInputs: () => {
    const { rows, pallet, constraints } = get()
    const errors = rows.flatMap((row, i) => rowErrors(row, i))
    if (errors.length > 0) return { errors }

    const skus: MixedSku[] = rows.map((row) => ({
      sku_id: row.sku_id.trim(),
      name: row.name.trim() === '' ? null : row.name.trim(),
      length_mm: row.length.value!,
      width_mm: row.width.value!,
      height_mm: row.height.value!,
      weight_kg: row.weight.value!,
      qty: Math.round(row.qty.value!),
      allowed_upright: row.allowed_upright,
      max_load_on_top_kg: row.max_load_on_top.value,
      top_only: row.top_only,
    }))

    const candidate = { schema_version: 4 as const, mode: 'mixed_pallet' as const, skus, pallet, constraints }
    const parsed = mixedPalletInputsSchema.safeParse(candidate)
    if (!parsed.success) {
      return { errors: parsed.error.issues.map((issue) => `${issue.path.join('.')}: ${issue.message}`) }
    }
    return parsed.data
  },
}))
