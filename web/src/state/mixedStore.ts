import { create } from 'zustand'
import { newMixedPalletInputs } from '../lib/mixedDefaults.ts'
import { mixedPalletInputsSchema } from '../lib/mixedSchema.ts'
import type { MixedConstraints, MixedPallet, MixedPalletInputs, MixedSku } from '../lib/mixedSchema.ts'
import type { Upright, UnitSystem } from '../lib/schema.ts'
import { formatInputLength, formatInputWeight } from '../lib/units.ts'
import type { SharePayloadV4 } from '../lib/share.ts'
import { useAppStore } from './store.ts'

const MAX_ROWS = 150

/** Project identity (mirrors `store.ts`'s `ProjectRef`/`caseStore.ts`'s `CaseProjectRef`). */
type MixedProjectRef = { id: string; name: string; version: number }

/** Shared-session bookkeeping for a v4 share link (mirrors `store.ts`'s `SharedInfo`, minus
 * `solverVersion`/`requestedSel` — a mixed-pallet share payload (spec §7) carries no solver
 * version and its "requested selection" is a build id, not a solution key). */
type MixedSharedInfo = { requestedBuildId: string | null }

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
  // Appended by task W6 (controller ruling R2): project/share identity, mirroring
  // `store.ts`/`caseStore.ts`'s own `project`/`projectName`/`readOnly`/`shared` shape so
  // `TopBar`'s mixed-mode actions (New/Open/Save/Share/Duplicate) have somewhere to live.
  project: MixedProjectRef | null
  projectName: string
  readOnly: boolean
  shared: MixedSharedInfo | null
  // Appended by task W8 (controller ruling R23: criterion 8 Build-pallets button fallback):
  // true for exactly one armed auto-build — an explicit "Build pallets" press for a large
  // order, or a shared/loaded-project open above the threshold ("build once on open") —
  // `useMixedPallet` reads this to gate the query on top of its own debounce/validity checks
  // and disarms it itself once that one build settles, so the next edit needs another press.
  buildArmed: boolean
  // Appended by task W9 (controller ruling R27.1: order-grid units bug): the unit system
  // every row's `raw` display string was last formatted for — independent of the app's live
  // `unitSystem` (`useAppStore`), which can already have changed (e.g. toggled in Pallet/Case
  // mode) before Mixed mode is ever opened or before this store is next told to reformat.
  // `OrderGrid.tsx` compares this against the live `unitSystem` on every render and calls
  // `reformatForUnit` the moment they disagree, so a grid never shows e.g. inch values while
  // the app reads Metric. `freshMixedState`/`loadInputs` (and therefore `loadProject`/
  // `loadFromShare`) set this to the unit they actually formatted rows for; `reformatForUnit`
  // is the only action that changes it without also replacing the whole row set.
  displayUnit: UnitSystem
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
  // --- Appended by task W6 (controller ruling R2: project/share actions) -------------------
  setProjectName: (name: string) => void
  /** Replaces rows/pallet/constraints from a `MixedPalletInputs`, formatting every row's cells
   * for `unit` (shared by `loadProject`/`loadFromShare`; never touches project/share identity
   * itself, so each caller controls that separately). */
  loadInputs: (inputs: MixedPalletInputs, unit: UnitSystem) => void
  /** Loads a v4 project (mirrors `store.ts`/`caseStore.ts`'s own `loadProject`): `unit` is the
   * project's own `unit_system` (read by the caller, `dispatchProjectLoad`, off `api.Project`
   * — kept structural here rather than importing `api.ts`'s `Project` type, same reasoning as
   * `caseStore.ts`'s `CaseProjectLike`: this store never depends on the API client module).
   * `selected_solution_key` carries the saved `selectedBuildId` (reusing the generic project
   * field; mixed has no "solution key" of its own). */
  loadProject: (
    p: { id: string; name: string; version: number; inputs: MixedPalletInputs; selected_solution_key: string | null },
    unit: UnitSystem,
  ) => void
  /** Loads a v4 share payload (spec §7): marks the session shared/read-only, same shape as
   * `store.ts`'s `enterShared`. */
  loadFromShare: (payload: SharePayloadV4) => void
  exitShared: () => void
  // --- Appended by task W8 (controller ruling R23) ----------------------------------------
  /** Arms the one-shot auto-build (see `MixedState.buildArmed`'s doc comment). */
  armBuild: () => void
  /** Disarms it; `useMixedPallet` calls this itself once the armed build's fetch has started,
   * so a large order's auto-run stays a single press-triggered build, not a standing one. */
  disarmBuild: () => void
  // --- Appended by task W9 (controller ruling R27.1) --------------------------------------
  /** Reformats every row's valid numeric cells' `raw` display text from their canonical mm/kg
   * values for `unit` (never touches a cell whose `value` is currently `null` — blank, or an
   * unparsed/invalid raw string — since there is no canonical value to reformat from; that
   * cell's raw text is left exactly as the user typed it) and records `displayUnit = unit`.
   * `OrderGrid.tsx` calls this whenever the live app `unitSystem` disagrees with
   * `displayUnit`, covering both an in-place unit toggle and "Mixed mode mounted while the
   * store's rows were still formatted for a unit set before the user ever opened it". */
  reformatForUnit: (unit: UnitSystem) => void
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
    project: null,
    projectName: 'Untitled project',
    readOnly: false,
    shared: null,
    buildArmed: false,
    displayUnit: unit,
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
  // W9-I1 (controller ruling R32): seeds from `useAppStore`'s live `unitSystem` at the
  // moment this module first evaluates, rather than a hardcoded `'imperial'` literal — the
  // two stores have no import cycle (`store.ts` and everything it imports never import
  // `mixedStore.ts`), so this is safe. Not a correctness fix on its own (R27.1's
  // `OrderGrid.tsx` `useLayoutEffect` reconciliation already resyncs any mismatch before
  // paint), just removes the mismatch at its source.
  ...freshMixedState(useAppStore.getState().unitSystem),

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

  // --- Appended by task W6 (controller ruling R2: project/share actions) -------------------

  setProjectName: (name) => set({ projectName: name }),

  loadInputs: (inputs, unit) =>
    set({
      rows: inputs.skus.map((sku) => skuToRow(sku, unit)),
      pallet: { ...inputs.pallet },
      constraints: { ...inputs.constraints },
      displayUnit: unit,
    }),

  // `selected_solution_key` carries the saved `selectedBuildId` (R2); clears view/edit state
  // left over from whatever was open before (visibleLayers/topView/fieldErrors), the same
  // "a project switch invalidates view-only state" rule `store.ts`/`caseStore.ts` apply.
  loadProject: (p, unit) => {
    get().loadInputs(p.inputs, unit)
    set({
      project: { id: p.id, name: p.name, version: p.version },
      projectName: p.name,
      selectedBuildId: p.selected_solution_key,
      visibleLayers: 1,
      topView: false,
      fieldErrors: {},
      readOnly: false,
      shared: null,
    })
  },

  loadFromShare: (payload) => {
    get().loadInputs(payload.inputs, payload.unit_system)
    set({
      selectedBuildId: payload.view.selected_build,
      visibleLayers: payload.view.visible_layers,
      topView: false,
      fieldErrors: {},
      project: null,
      projectName: 'Shared view',
      readOnly: true,
      shared: { requestedBuildId: payload.view.selected_build },
    })
  },

  exitShared: () => set({ shared: null, readOnly: false }),

  // --- Appended by task W8 (controller ruling R23: Build-pallets button + stale state) ------

  armBuild: () => set({ buildArmed: true }),

  disarmBuild: () => set({ buildArmed: false }),

  // --- Appended by task W9 (controller ruling R27.1: order-grid units bug) -----------------

  reformatForUnit: (unit) => {
    const reformat = (cell: NumericCell, format: (v: number, u: UnitSystem) => string): NumericCell =>
      cell.value === null ? cell : { raw: format(cell.value, unit), value: cell.value }

    const rows = get().rows.map((row) => ({
      ...row,
      length: reformat(row.length, formatInputLength),
      width: reformat(row.width, formatInputLength),
      height: reformat(row.height, formatInputLength),
      weight: reformat(row.weight, formatInputWeight),
      max_load_on_top: reformat(row.max_load_on_top, formatInputWeight),
    }))
    set({ rows, displayUnit: unit })
  },
}))
