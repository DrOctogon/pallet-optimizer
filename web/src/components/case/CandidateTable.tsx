import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { formatPercent, formatWeight, gToOz, m2ToFt2 } from '../../lib/units.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import type { CaseDesignResultV3, CandidateV3 } from '../../lib/caseSchemaV3.ts'
import { createCase } from '../../lib/casesApi.ts'
import type { NewCustomCase } from '../../lib/casesApi.ts'
import { rankVehicleRows, VehicleRankCells } from '../vehicle/VehicleRankCells.tsx'
import type { VehicleRankProps } from '../vehicle/VehicleRankCells.tsx'
import { useEstimate } from '../../lib/shippingApi.ts'
import type { ByCarrier, EstimateRequest, PackageEstimate } from '../../lib/shippingSchema.ts'
import { ParcelFlags } from '../shipping/ParcelFlags.tsx'

/** The slice of `CaseDesignResultV3` this table reads (task W5, §9); deliberately omits
 * `excluded` so a `CaseNotices`-style widened result (see that component's `reason` note)
 * is still assignable. */
export type CaseResultForTable = Pick<CaseDesignResultV3, 'schema_version' | 'solver_version' | 'candidates' | 'meta'>

const MAX_COMPARE = 3

const NOT_PROVEN_TOOLTIP = 'The pallet count shown may not be the maximum. Open on pallet to run the full search for this case.'
const BEST_TRADEOFF_TOOLTIP = 'Balances units per pallet, case fill and total board weight per unit.'
const SORT_NOTE = 'Sorted by units per pallet; the best trade-offs are marked'

/** §5.3's two new derived warnings and the plain-words reason each names in the Derived
 * badge's tooltip (§9: "add a derived badge with a tooltip naming which warning"). */
const DERIVED_WARNING_TEXT: Record<string, string> = {
  DERIVED_INNER_BLANK: 'the inner carton blank is a bounding-rectangle estimate',
  DERIVED_PAPERBOARD: 'the paperboard weight is derived from a related grade, not measured',
}

/** Trims a one-decimal numeric string's trailing `.0` (e.g. `408.0` → `408`). */
function trimDec1(n: number): string {
  const s = n.toFixed(1)
  return s.endsWith('.0') ? s.slice(0, -2) : s
}

function formatOutsideDims(d: { length: number; width: number; height: number }, u: UnitSystem): string {
  if (u === 'imperial') {
    const toIn = (mm: number) => (mm / 25.4).toFixed(2)
    return `${toIn(d.length)} × ${toIn(d.width)} × ${toIn(d.height)} in`
  }
  return `${trimDec1(d.length)} × ${trimDec1(d.width)} × ${trimDec1(d.height)} mm`
}

function formatArrangement(c: CandidateV3): string {
  const { nx, ny, nz, product_axes } = c.arrangement
  return `${nx} × ${ny} × ${nz}, ${product_axes[0]} along length`
}

/** The inner's own product arrangement (§9: "inner arrangement (`3×2×1`)"), mirroring
 * `formatArrangement`'s case-level rendering but for `candidate.inner.arrangement`. */
function formatInnerArrangement(arrangement: { nx: number; ny: number; nz: number; product_axes: readonly [string, string, string] }): string {
  const { nx, ny, nz, product_axes } = arrangement
  return `${nx} × ${ny} × ${nz}, ${product_axes[0]} along length`
}

function formatBoardAreaPerUnit(m2: number, u: UnitSystem): string {
  return u === 'imperial' ? `${m2ToFt2(m2).toFixed(3)} ft²` : `${m2.toFixed(4)} m²`
}

function formatBoardWeightPerUnit(g: number, u: UnitSystem): string {
  return u === 'imperial' ? `${gToOz(g).toFixed(2)} oz` : `${g.toFixed(1)} g`
}

// --- Phase 6: Billable wt / Parcel flags columns (spec §1.2) ---------------------------

const KG_PER_LB = 0.45359237

/** Billable weight for the "Billable wt" column (spec §1.2: "the FedEx/UPS value, per
 * C1"). FedEx and UPS can disagree (e.g. the §2.2 worked example E6: FedEx 58 lb, UPS 90
 * lb, because UPS's `Large` rule forces a 90 lb floor) — shown as a single value when they
 * agree, or "FX x / UPS y" when they don't, so a real disagreement is never silently
 * collapsed into one (possibly wrong) number. Metric shows kg (converted exactly from the
 * wire's `billable_lb`, 1 dp) with the lb value in the tooltip, per the app's unit-system
 * convention elsewhere in this table (`formatWeight`). */
function formatBillableWeight(estimate: ByCarrier, u: UnitSystem): { text: string; title: string } {
  const fx = estimate.fedex.billable_lb
  const ups = estimate.ups.billable_lb
  const same = fx === ups
  if (u === 'imperial') {
    const text = same ? `${fx} lb` : `FX ${fx} / UPS ${ups} lb`
    return { text, title: text }
  }
  const toKg = (lb: number) => (lb * KG_PER_LB).toFixed(1)
  const text = same ? `${toKg(fx)} kg` : `FX ${toKg(fx)} / UPS ${toKg(ups)} kg`
  const title = same ? `${fx} lb` : `FX ${fx} / UPS ${ups} lb`
  return { text, title }
}

/** Builds the one `/api/shipping/estimate` request for every candidate in the result set
 * (spec §1.2: "computed for every candidate ... by one call per result set"), keyed by
 * `candidate_key` so the response maps straight back onto rows regardless of sort order. */
function buildEstimateRequest(candidates: CandidateV3[]): EstimateRequest {
  return {
    schema_version: 1,
    packages: candidates.map((c) => ({
      ref: c.candidate_key,
      length_mm: c.outside_mm.length,
      width_mm: c.outside_mm.width,
      height_mm: c.outside_mm.height,
      weight_kg: c.gross_weight_kg,
    })),
    handling_units: [],
  }
}


/** Renders a header label with an explicit `<wbr />` after every `/` (V1 fix round 2,
 * controller finding 3: "Board/unit" and "Board weight/unit" touched at 1440). Round 1's
 * `overflow-wrap: normal` assumed browsers always treat `/` as a soft-wrap opportunity per
 * UAX14 — measured in real Chromium, "BOARD/UNIT" did NOT wrap there and instead overflowed
 * its own column by ~6px, closing the gap to the next header to ~2px. `<wbr />` is an
 * unconditional break opportunity, independent of that line-breaking-rule ambiguity. */
function renderHeaderLabel(label: string) {
  return label.split('/').map((part, i) => (
    <Fragment key={i}>
      {i > 0 && (
        <>
          /<wbr />
        </>
      )}
      {part}
    </Fragment>
  ))
}

type ColumnKey =
  | 'rank'
  | 'units_per_case'
  | 'units_per_pallet'
  | 'units_per_inner'
  | 'inner_arrangement'
  | 'inner_size'
  | 'paperboard_per_unit'
  | 'arrangement'
  | 'outside'
  | 'case_fill'
  | 'pallet_fill'
  | 'board_per_unit'
  | 'board_weight_per_unit'
  | 'gross'

type ColumnDef = {
  key: ColumnKey
  label: string
  sortValue: (c: CandidateV3) => number
  render: (c: CandidateV3, u: UnitSystem) => string
}

const RANK_COLUMN: ColumnDef = { key: 'rank', label: 'Rank', sortValue: (c) => c.rank, render: (c) => String(c.rank) }

const UNITS_PALLET_COLUMN: ColumnDef = {
  key: 'units_per_pallet',
  label: 'Units/pallet',
  sortValue: (c) => c.units_per_pallet,
  render: (c) => c.units_per_pallet.toLocaleString('en-US'),
}

const UNITS_CASE_COLUMN: ColumnDef = {
  key: 'units_per_case',
  label: 'Units/case',
  sortValue: (c) => c.units_per_case,
  render: (c) => String(c.units_per_case),
}

/** §9: "with an inner, show units/inner, inner arrangement (`3×2×1`), inner size,
 * paperboard/unit, total board/unit" — only rendered when at least one visible candidate has
 * an inner (`columnsFor`); a candidate with no inner (shouldn't occur alongside one that does,
 * since a single request's `inner` is either present for every candidate or absent for all)
 * shows "—" defensively. Controller ruling: "total board/unit" is its own inner-only extra
 * column (`board_weight_per_unit_g`, the paperboard + corrugated total) alongside the other
 * inner columns — it is not the same column as the always-present, corrugated-only renamed
 * "Case board/unit" in `REST_COLUMNS`. */
const INNER_COLUMNS: ColumnDef[] = [
  {
    key: 'units_per_inner',
    label: 'Units/inner',
    sortValue: (c) => c.inner?.arrangement.units ?? 0,
    render: (c) => (c.inner ? String(c.inner.arrangement.units) : '—'),
  },
  {
    key: 'inner_arrangement',
    label: 'Inner arrangement',
    sortValue: (c) => (c.inner ? c.inner.arrangement.nx * c.inner.arrangement.ny * c.inner.arrangement.nz : 0),
    render: (c) => (c.inner ? formatInnerArrangement(c.inner.arrangement) : '—'),
  },
  {
    key: 'inner_size',
    label: 'Inner size',
    sortValue: (c) => (c.inner ? c.inner.outside_mm.length * c.inner.outside_mm.width * c.inner.outside_mm.height : 0),
    render: (c, u) => (c.inner ? formatOutsideDims(c.inner.outside_mm, u) : '—'),
  },
  {
    key: 'paperboard_per_unit',
    label: 'Paperboard/unit',
    sortValue: (c) => c.paperboard_weight_per_unit_g,
    render: (c, u) => formatBoardWeightPerUnit(c.paperboard_weight_per_unit_g, u),
  },
  {
    key: 'board_weight_per_unit',
    label: 'Total board/unit',
    sortValue: (c) => c.board_weight_per_unit_g,
    render: (c, u) => formatBoardWeightPerUnit(c.board_weight_per_unit_g, u),
  },
]

/** Always-present columns other than Rank/Units-per-pallet/Units-per-case (§9: those three
 * come first, in that order, then the inner columns when present, per the brief). "Board/unit"
 * is renamed "Case board/unit" (§9) — same field, same formula, label only; `board_area_per_unit_m2`
 * is inherited unchanged from v2 (§5.4) and keeps its original corrugated-only meaning whether
 * or not the candidate has an inner. "Total board/unit" (the paperboard + corrugated weight
 * total) is a separate, inner-only column in `INNER_COLUMNS`, not this one. */
const REST_COLUMNS: ColumnDef[] = [
  {
    key: 'arrangement',
    label: 'Arrangement',
    sortValue: (c) => c.arrangement.nx * c.arrangement.ny * c.arrangement.nz,
    render: (c) => formatArrangement(c),
  },
  {
    key: 'outside',
    label: 'Outside size',
    sortValue: (c) => c.outside_mm.length * c.outside_mm.width * c.outside_mm.height,
    render: (c, u) => formatOutsideDims(c.outside_mm, u),
  },
  { key: 'case_fill', label: 'Case fill', sortValue: (c) => c.case_fill, render: (c) => formatPercent(c.case_fill) },
  { key: 'pallet_fill', label: 'Pallet fill', sortValue: (c) => c.pallet.cube_efficiency, render: (c) => formatPercent(c.pallet.cube_efficiency) },
  {
    key: 'board_per_unit',
    label: 'Case board/unit',
    sortValue: (c) => c.board_area_per_unit_m2,
    render: (c, u) => formatBoardAreaPerUnit(c.board_area_per_unit_m2, u),
  },
  { key: 'gross', label: 'Gross', sortValue: (c) => c.gross_weight_kg, render: (c, u) => formatWeight(c.gross_weight_kg, u) },
]

/** Builds the visible column list: Rank, Units/pallet, Units/case always first and in that
 * order (Phase 2 rule, §9), then the inner columns when `hasInner`, then the rest. */
function columnsFor(hasInner: boolean): ColumnDef[] {
  return [RANK_COLUMN, UNITS_PALLET_COLUMN, UNITS_CASE_COLUMN, ...(hasInner ? INNER_COLUMNS : []), ...REST_COLUMNS]
}

type Badge = { label: string; title?: string; variant: 'success' | 'neutral' }

/** The two §5.3 derived warnings (R8: `candidateV3Schema.warnings` now admits them, so no
 * cast is needed here). */
function derivedBadgeFor(c: CandidateV3): Badge | null {
  const keys = (['DERIVED_INNER_BLANK', 'DERIVED_PAPERBOARD'] as const).filter((k) => c.warnings.includes(k))
  if (keys.length === 0) return null
  return { label: 'Derived', title: keys.map((k) => DERIVED_WARNING_TEXT[k]).join('; '), variant: 'neutral' }
}

function badgesFor(c: CandidateV3): Badge[] {
  const badges: Badge[] = []
  if (c.best_tradeoff) badges.push({ label: '★ Best trade-off', title: BEST_TRADEOFF_TOOLTIP, variant: 'success' })
  badges.push(
    c.pallet.proven_optimal
      ? { label: 'Proven', variant: 'success' }
      : { label: 'Not proven', title: NOT_PROVEN_TOOLTIP, variant: 'neutral' },
  )
  if (c.warnings.includes('HEAVY_CASE')) badges.push({ label: 'Heavy', variant: 'neutral' })
  const derived = derivedBadgeFor(c)
  if (derived) badges.push(derived)
  return badges
}

/** Builds the `/api/cases` POST body for "Save this case" from a candidate's outside size and
 * the case spec/product name currently in the store (Wave B ruling: `createCase` from `casesApi.ts`). */
function buildNewCustomCase(candidate: CandidateV3): NewCustomCase {
  const { case: caseSpec, product } = useCaseStore.getState().inputs
  const dims = candidate.outside_mm
  const name = product.name.trim() !== '' ? `${product.name.trim()} case` : `Case ${trimDec1(dims.length)} × ${trimDec1(dims.width)} × ${trimDec1(dims.height)}`
  return {
    name,
    basis: 'outside',
    dims_mm: dims,
    style: caseSpec.style,
    board: caseSpec.board,
    allowances: caseSpec.allowances,
    blank: caseSpec.blank,
    dividers: caseSpec.dividers,
    rounding_mm: caseSpec.rounding_mm,
  }
}

/**
 * The candidate table (W5, §9): sortable columns including the §9 inner columns and renamed
 * board columns, best-trade-off/proven/heavy/derived badges, a "Save this case" row action
 * and keyboard-operable roving selection with compare checkboxes, mirroring slice 1's
 * `SolutionTable`. Renders nothing when there are no candidates (`CaseNotices` carries that
 * message). Selection and compare live in `useCaseStore`, not `useAppStore`.
 */
export function CandidateTable({
  result,
  isCurrent = true,
  onVisibleChange,
  ...vehicle
}: { result: CaseResultForTable; isCurrent?: boolean; onVisibleChange?: (visible: CandidateV3[], sortLabel: string) => void } & VehicleRankProps) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const selectedKey = useCaseStore((s) => s.selectedKey)
  const select = useCaseStore((s) => s.select)
  const compareKeys = useCaseStore((s) => s.compareKeys)
  const toggleCompare = useCaseStore((s) => s.toggleCompare)
  const [sort, setSort] = useState<{ key: ColumnKey; direction: 'asc' | 'desc' } | null>(null)
  const [savedKeys, setSavedKeys] = useState<Set<string>>(new Set())
  const rowRefs = useRef<Map<string, HTMLTableRowElement>>(new Map())
  const lastReportRef = useRef<string>('')

  const byRank = useMemo(() => [...result.candidates].sort((a, b) => a.rank - b.rank), [result.candidates])
  const hasInner = useMemo(() => byRank.some((c) => c.inner !== null), [byRank])
  const columns = useMemo(() => columnsFor(hasInner), [hasInner])

  const visible = useMemo(() => {
    if (!sort) return rankVehicleRows(byRank, c => c.candidate_key, vehicle.vehicleRanking)
    const col = columns.find((c) => c.key === sort.key)!
    const sorted = [...byRank].sort((a, b) => col.sortValue(a) - col.sortValue(b))
    if (sort.direction === 'desc') sorted.reverse()
    return rankVehicleRows(sorted, c => c.candidate_key, vehicle.vehicleRanking)
  }, [byRank, sort, columns, vehicle.vehicleRanking])

  // Phase 6 (spec §1.2): one `/api/shipping/estimate` call for every candidate in the
  // result set, keyed by `candidate_key`, backing both the "Billable wt"/"Parcel flags"
  // columns below and (via `onVisibleChange`) the case designer's ShippingPanel.
  const estimateRequest = useMemo(() => buildEstimateRequest(byRank), [byRank])
  const { data: estimateData } = useEstimate(estimateRequest.packages.length > 0 ? estimateRequest : null)
  const estimateByRef = useMemo(() => {
    const map = new Map<string, PackageEstimate>()
    estimateData?.packages.forEach((p) => map.set(p.ref, p))
    return map
  }, [estimateData])

  // "sorted by {active sort}" for ShippingPanel's "Quote shipping for top 5" line (spec
  // §1.2 P-C1) — the unsorted default order is by rank (see `visible` above), so that's
  // the label when no column has been clicked yet.
  const activeSortLabel = sort ? columns.find((c) => c.key === sort.key)?.label ?? sort.key : 'Rank'

  useEffect(() => {
    if (!onVisibleChange) return
    const report = JSON.stringify({ keys: visible.map((c) => c.candidate_key), activeSortLabel })
    if (report === lastReportRef.current) return
    lastReportRef.current = report
    onVisibleChange(visible, activeSortLabel)
  }, [visible, activeSortLabel, onVisibleChange])

  useEffect(() => {
    if (!isCurrent) return
    const visibleKeys = visible.map((c) => c.candidate_key)
    if (selectedKey !== null && visibleKeys.includes(selectedKey)) return
    select(visible[0]?.candidate_key ?? null)
  }, [visible, selectedKey, select, isCurrent])

  if (result.candidates.length === 0) return null

  const rovingKey = visible.some((c) => c.candidate_key === selectedKey) ? selectedKey : visible[0]?.candidate_key ?? null
  const rankOne = byRank.find((c) => c.rank === 1)
  const showSortNote = rankOne !== undefined && !rankOne.best_tradeoff

  function handleSort(key: ColumnKey) {
    setSort((prev) => {
      if (!prev || prev.key !== key) return { key, direction: 'asc' }
      return { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' }
    })
  }

  function selectRow(key: string) {
    if (!isCurrent) return
    select(key)
  }

  function moveSelection(delta: number) {
    if (!isCurrent) return
    const idx = visible.findIndex((c) => c.candidate_key === selectedKey)
    const nextIdx = Math.min(Math.max((idx === -1 ? 0 : idx) + delta, 0), visible.length - 1)
    const next = visible[nextIdx]
    if (next) {
      select(next.candidate_key)
      rowRefs.current.get(next.candidate_key)?.focus()
    }
  }

  function moveToEdge(edge: 'start' | 'end') {
    if (!isCurrent) return
    const next = edge === 'start' ? visible[0] : visible[visible.length - 1]
    if (next) {
      select(next.candidate_key)
      rowRefs.current.get(next.candidate_key)?.focus()
    }
  }

  function onRowKeyDown(e: KeyboardEvent<HTMLTableRowElement>, key: string) {
    // Only act on keys targeting the row itself; keys bubbling from inner controls (e.g. the
    // compare checkbox's Space/Enter activation) keep their native behaviour untouched.
    if (e.target !== e.currentTarget) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      moveSelection(1)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      moveSelection(-1)
    } else if (e.key === 'Home') {
      e.preventDefault()
      moveToEdge('start')
    } else if (e.key === 'End') {
      e.preventDefault()
      moveToEdge('end')
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      selectRow(key)
    }
  }

  function handleSave(candidate: CandidateV3) {
    createCase(buildNewCustomCase(candidate))
      .then(() => setSavedKeys((prev) => new Set(prev).add(candidate.candidate_key)))
      .catch(() => {
        /* W7 wiring adds user-facing error surfacing; saving failure here is not fatal to the table. */
      })
  }

  return (
    <div className="candidate-table">
      {showSortNote && !vehicle.vehicleSettings?.rank_by_vehicle && <p data-testid="candidate-sort-note">{SORT_NOTE}</p>}
      <table data-testid="candidate-table">
        <thead>
          <tr>
            <th scope="col" className="col-compare">Compare</th>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`col-${c.key}`} aria-sort={vehicle.vehicleSettings?.rank_by_vehicle ? 'none' : sort?.key === c.key ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}>
                <button type="button" onClick={() => handleSort(c.key)}>
                  {renderHeaderLabel(c.label)}
                </button>
              </th>
            ))}
            {vehicle.vehicleSettings?.rank_by_vehicle && <><th scope="col" className="col-pallets_per_vehicle">Pallets/vehicle</th><th scope="col" className="col-units_per_vehicle" aria-sort="descending">Units/vehicle</th></>}
            <th scope="col" className="col-billable_wt">Billable wt</th>
            <th scope="col" className="col-parcel_flags">Parcel flags</th>
            <th scope="col" className="col-badges">Badges</th>
            <th scope="col" className="col-actions">Actions</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((c) => {
            const isSelected = c.candidate_key === selectedKey
            const badges = badgesFor(c)
            const checked = compareKeys.includes(c.candidate_key)
            const compareDisabled = !isCurrent || (!checked && compareKeys.length >= MAX_COMPARE)
            const isRoving = c.candidate_key === rovingKey
            return (
              <tr
                key={c.candidate_key}
                ref={(el) => {
                  if (el) rowRefs.current.set(c.candidate_key, el)
                  else rowRefs.current.delete(c.candidate_key)
                }}
                data-testid={`candidate-row-${c.candidate_key}`}
                aria-selected={isSelected}
                tabIndex={isRoving ? 0 : -1}
                onClick={() => selectRow(c.candidate_key)}
                onKeyDown={(e) => onRowKeyDown(e, c.candidate_key)}
              >
                <td className="col-compare">
                  <input
                    type="checkbox"
                    data-testid={`compare-${c.candidate_key}`}
                    aria-label={`Compare rank ${c.rank}, ${c.units_per_pallet} units per pallet`}
                    checked={checked}
                    disabled={compareDisabled}
                    title={compareDisabled && !checked ? 'Compare up to 3 candidates' : undefined}
                    onClick={(e) => e.stopPropagation()}
                    onChange={() => toggleCompare(c.candidate_key)}
                  />
                </td>
                {columns.map((col) => (
                  <td key={col.key} data-testid={`cell-${col.key}`} className={`col-${col.key}`}>
                    {col.render(c, unitSystem)}
                  </td>
                ))}
                <VehicleRankCells {...vehicle} rowKey={c.candidate_key} unitSystem={unitSystem} />
                {(() => {
                  const pkgEstimate = estimateByRef.get(c.candidate_key)
                  if (!pkgEstimate) {
                    return (
                      <>
                        <td data-testid="cell-billable_wt" className="col-billable_wt">—</td>
                        <td data-testid="cell-parcel_flags" className="col-parcel_flags">—</td>
                      </>
                    )
                  }
                  const billable = formatBillableWeight(pkgEstimate.by_carrier, unitSystem)
                  return (
                    <>
                      <td data-testid="cell-billable_wt" className="col-billable_wt" title={billable.title}>
                        {billable.text}
                      </td>
                      <td data-testid="cell-parcel_flags" className="col-parcel_flags">
                        <ParcelFlags estimate={pkgEstimate.by_carrier} />
                      </td>
                    </>
                  )
                })()}
                <td data-testid="cell-badges" className="badges-cell col-badges">
                  <span className="badges-cell-inner">
                    {badges.map((b) => (
                      <span key={b.label} className={b.variant === 'success' ? 'badge badge-success' : 'badge badge-neutral'} title={b.title}>
                        {b.label}
                      </span>
                    ))}
                  </span>
                </td>
                <td className="col-actions">
                  <button type="button" onClick={(e) => (e.stopPropagation(), handleSave(c))} disabled={savedKeys.has(c.candidate_key)}>
                    {savedKeys.has(c.candidate_key) ? 'Saved' : 'Save this case'}
                  </button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
