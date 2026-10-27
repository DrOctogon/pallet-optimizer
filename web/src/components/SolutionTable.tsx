import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { useAppStore } from '../state/store.ts'
import { formatLength, formatPercent, formatWeight } from '../lib/units.ts'
import type { Family, Solution, SolveResult } from '../lib/schema.ts'
import { rankVehicleRows, VehicleRankCells } from './vehicle/VehicleRankCells.tsx'
import type { VehicleRankProps } from './vehicle/VehicleRankCells.tsx'

export const FAMILY_LABELS: Record<Family, string> = {
  column: 'Column',
  two_block: 'Two-block',
  pinwheel: 'Pinwheel',
  guillotine: 'Guillotine',
  optimized: 'Optimized',
}

export const STACK_LABELS: Record<Solution['stack_mode'], string> = {
  column: 'Column',
  interlock: 'Interlock',
}

export const UPRIGHT_LABELS: Record<Solution['upright'], string> = {
  H: 'Upright',
  W: 'On side',
  L: 'On end',
}

const FAMILY_FILTER_OPTIONS: Family[] = ['column', 'two_block', 'pinwheel', 'guillotine', 'optimized']

const MAX_COMPARE = 3

type SortKey =
  | 'cases_per_pallet'
  | 'cases_per_layer'
  | 'layers'
  | 'load_height_mm'
  | 'gross_weight_kg'
  | 'cube_efficiency'
  | 'area_efficiency'
  | 'family'
  | 'stack_mode'
  | 'upright'

type SortState = { key: SortKey; direction: 'asc' | 'desc' } | null

type ColumnDef = {
  key: SortKey
  label: string
  sortValue: (s: Solution) => number | string
  render: (s: Solution, unitSystem: 'imperial' | 'metric') => string
}

const COLUMNS: ColumnDef[] = [
  { key: 'cases_per_pallet', label: 'Cases/pallet', sortValue: (s) => s.cases_per_pallet, render: (s) => String(s.cases_per_pallet) },
  { key: 'cases_per_layer', label: 'Cases/layer', sortValue: (s) => s.cases_per_layer, render: (s) => String(s.cases_per_layer) },
  { key: 'layers', label: 'Layers', sortValue: (s) => s.layers, render: (s) => String(s.layers) },
  { key: 'load_height_mm', label: 'Height', sortValue: (s) => s.load_height_mm, render: (s, u) => formatLength(s.load_height_mm, u) },
  { key: 'gross_weight_kg', label: 'Gross weight', sortValue: (s) => s.gross_weight_kg, render: (s, u) => formatWeight(s.gross_weight_kg, u) },
  { key: 'cube_efficiency', label: 'Cube %', sortValue: (s) => s.cube_efficiency, render: (s) => formatPercent(s.cube_efficiency) },
  { key: 'area_efficiency', label: 'Area %', sortValue: (s) => s.area_efficiency, render: (s) => formatPercent(s.area_efficiency) },
  { key: 'family', label: 'Pattern', sortValue: (s) => FAMILY_LABELS[s.family], render: (s) => FAMILY_LABELS[s.family] },
  { key: 'stack_mode', label: 'Stack', sortValue: (s) => STACK_LABELS[s.stack_mode], render: (s) => STACK_LABELS[s.stack_mode] },
  { key: 'upright', label: 'Upright', sortValue: (s) => UPRIGHT_LABELS[s.upright], render: (s) => UPRIGHT_LABELS[s.upright] },
]

function badgesFor(s: Solution, searchComplete: boolean): string[] {
  const badges: string[] = []
  if (s.proven_optimal) badges.push('Proven optimal')
  if (!searchComplete) badges.push('Search incomplete')
  return badges
}

/**
 * The solution table (§8): sortable columns, pattern filter chips, per-row compare
 * checkboxes (max 3) and keyboard-operable row selection. Takes the SolveResult as a
 * prop; reads/writes selection, compare and filter state from the store. Renders
 * nothing when the solver returned zero solutions (Notices carries that message).
 */
export function SolutionTable({ result, isCurrent = true, ...vehicle }: { result: SolveResult; isCurrent?: boolean } & VehicleRankProps) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const select = useAppStore((s) => s.select)
  const compareKeys = useAppStore((s) => s.compareKeys)
  const toggleCompare = useAppStore((s) => s.toggleCompare)
  const familyFilter = useAppStore((s) => s.familyFilter)
  const setFamilyFilter = useAppStore((s) => s.setFamilyFilter)
  const [sort, setSort] = useState<SortState>(null)
  const rowRefs = useRef<Map<string, HTMLTableRowElement>>(new Map())

  const visible = useMemo(() => {
    const base = [...new Map((familyFilter.length === 0 ? result.solutions : result.solutions.filter((s) => familyFilter.includes(s.family))).map(s => [s.solution_key, s])).values()]
    if (!sort) return rankVehicleRows(base, s => s.solution_key, vehicle.vehicleRanking)
    const col = COLUMNS.find((c) => c.key === sort.key)!
    const sorted = [...base].sort((a, b) => {
      const av = col.sortValue(a)
      const bv = col.sortValue(b)
      if (av < bv) return -1
      if (av > bv) return 1
      return 0
    })
    if (sort.direction === 'desc') sorted.reverse()
    return rankVehicleRows(sorted, s => s.solution_key, vehicle.vehicleRanking)
  }, [result.solutions, familyFilter, sort, vehicle.vehicleRanking])

  // Only reselect against a result that actually belongs to the current, settled
  // inputs (§review Critical #2) — never against stale `keepPreviousData` shown while
  // a newer solve (from loadProject/enterShared/an input edit) is still in flight.
  useEffect(() => {
    if (!isCurrent) return
    const visibleKeys = visible.map((s) => s.solution_key)
    if (selectedKey !== null && visibleKeys.includes(selectedKey)) return
    select(visible[0]?.solution_key ?? null)
  }, [visible, selectedKey, select, isCurrent])

  if (result.solutions.length === 0) return null

  const rovingKey = visible.some((s) => s.solution_key === selectedKey) ? selectedKey : visible[0]?.solution_key ?? null

  function handleSort(key: SortKey) {
    setSort((prev) => {
      if (!prev || prev.key !== key) return { key, direction: 'desc' }
      return { key, direction: prev.direction === 'desc' ? 'asc' : 'desc' }
    })
  }

  function toggleFamily(f: Family) {
    setFamilyFilter(familyFilter.includes(f) ? familyFilter.filter((x) => x !== f) : [...familyFilter, f])
  }

  function moveSelection(delta: number) {
    const idx = visible.findIndex((s) => s.solution_key === selectedKey)
    const nextIdx = Math.min(Math.max((idx === -1 ? 0 : idx) + delta, 0), visible.length - 1)
    const next = visible[nextIdx]
    if (next) {
      select(next.solution_key)
      rowRefs.current.get(next.solution_key)?.focus()
    }
  }

  function moveToEdge(edge: 'start' | 'end') {
    const next = edge === 'start' ? visible[0] : visible[visible.length - 1]
    if (next) {
      select(next.solution_key)
      rowRefs.current.get(next.solution_key)?.focus()
    }
  }

  function onRowKeyDown(e: KeyboardEvent<HTMLTableRowElement>, key: string) {
    // Only act on keys targeting the row itself; keys bubbling up from inner
    // controls (e.g. the compare checkbox's Space/Enter activation) must keep
    // their native behaviour untouched.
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
      select(key)
    }
  }

  return (
    <div className="solution-table">
      <div className="pattern-filter" role="group" aria-label="Pattern filter">
        {FAMILY_FILTER_OPTIONS.map((f) => (
          <button key={f} type="button" aria-pressed={familyFilter.includes(f)} onClick={() => toggleFamily(f)}>
            {FAMILY_LABELS[f]}
          </button>
        ))}
      </div>
      <table data-testid="solution-table">
        <thead>
          <tr>
            <th scope="col">Compare</th>
            {COLUMNS.map((c) => (
              <th key={c.key} scope="col" aria-sort={vehicle.vehicleSettings?.rank_by_vehicle ? 'none' : sort?.key === c.key ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}>
                <button type="button" onClick={() => handleSort(c.key)}>
                  {c.label}
                </button>
              </th>
            ))}
            {vehicle.vehicleSettings?.rank_by_vehicle && <><th scope="col">Pallets/vehicle</th><th scope="col" aria-sort="descending">Units/vehicle</th></>}
            <th scope="col">Badges</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((s) => {
            const isSelected = s.solution_key === selectedKey
            const badges = badgesFor(s, result.meta.search_complete)
            const checked = compareKeys.includes(s.solution_key)
            const compareDisabled = !checked && compareKeys.length >= MAX_COMPARE
            const isRoving = s.solution_key === rovingKey
            return (
              <tr
                key={s.solution_key}
                ref={(el) => {
                  if (el) rowRefs.current.set(s.solution_key, el)
                  else rowRefs.current.delete(s.solution_key)
                }}
                data-testid={`solution-row-${s.solution_key}`}
                aria-selected={isSelected}
                tabIndex={isRoving ? 0 : -1}
                onClick={() => select(s.solution_key)}
                onKeyDown={(e) => onRowKeyDown(e, s.solution_key)}
              >
                <td>
                  <input
                    type="checkbox"
                    data-testid={`compare-${s.solution_key}`}
                    aria-label={`Compare ${FAMILY_LABELS[s.family]}, ${STACK_LABELS[s.stack_mode]}, ${UPRIGHT_LABELS[s.upright]}, ${s.cases_per_pallet} cases`}
                    checked={checked}
                    disabled={compareDisabled}
                    title={compareDisabled ? 'Compare up to 3 solutions' : undefined}
                    onClick={(e) => e.stopPropagation()}
                    onChange={() => toggleCompare(s.solution_key)}
                  />
                </td>
                {COLUMNS.map((c) => (
                  <td key={c.key} data-testid={`cell-${c.key}`}>
                    {c.render(s, unitSystem)}
                  </td>
                ))}
                <VehicleRankCells {...vehicle} rowKey={s.solution_key} unitSystem={unitSystem} />
                <td data-testid="cell-badges" className="badges-cell">
                  <span className="badges-cell-inner">
                    {badges.map((b) => (
                      <span key={b} className={b === 'Proven optimal' ? 'badge badge-success' : 'badge badge-neutral'}>
                        {b}
                      </span>
                    ))}
                  </span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
