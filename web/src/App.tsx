import { useEffect, useMemo, useState } from 'react'
import { QueryClient, QueryClientProvider, useQueries } from '@tanstack/react-query'
import { ApiError, solveRequest } from './lib/api.ts'
import { stableKey } from './lib/stableKey.ts'
import { unitLoadFromSolution } from './lib/unitLoad.ts'
import { useVehicleRanking } from './lib/useVehicleRanking.ts'
import { RankByVehicleSwitch } from './components/vehicle/RankByVehicleSwitch.tsx'
import { VehicleViewer3D } from './components/vehicle/VehicleViewer3D.tsx'
import type { UnitLoad } from './lib/vehicleSchema.ts'

import { InputPanel } from './components/InputPanel.tsx'
import { SolutionTable } from './components/SolutionTable.tsx'
import { CompareStrip } from './components/CompareStrip.tsx'
import { Notices } from './components/Notices.tsx'
import { Viewer3D } from './components/Viewer3D.tsx'
import { TopBar, defaultPalletForUnit } from './components/TopBar.tsx'
import { ModeSwitch } from './components/ModeSwitch.tsx'
import { CaseInputPanel } from './components/case/CaseInputPanel.tsx'
import { CandidateTable } from './components/case/CandidateTable.tsx'
import { CaseNotices } from './components/case/CaseNotices.tsx'
import { LongSearchNotice } from './components/case/LongSearchNotice.tsx'
import { CandidateCompare } from './components/case/CandidateCompare.tsx'
import { CaseViewer3D } from './components/case/CaseViewer3D.tsx'
import { useSolve } from './lib/useSolve.ts'
import { useCaseDesign } from './lib/useCaseDesign.ts'
import { useMixedPallet } from './lib/useMixedPallet.ts'
import { MixedTool } from './components/mixed/MixedTool.tsx'
import { CarriersDialog } from './components/shipping/CarriersDialog.tsx'
import { ShippingPanel } from './components/shipping/ShippingPanel.tsx'
import { FreightPanel } from './components/shipping/FreightPanel.tsx'
import { palletHandlingUnit, palletParcelPackages } from './lib/freightUnits.ts'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { useMixedStore } from './state/mixedStore.ts'
import { decodeShare } from './lib/share.ts'
import type { SharePayload, SharePayloadV1, SharePayloadV2, SharePayloadV3, SharePayloadV4 } from './lib/share.ts'
import type { CandidateV3 } from './lib/caseSchemaV3.ts'
import './App.css'

/**
 * Centre/bottom area: notices, compare strip and the 3D viewer sit above the solution
 * table, all driven by the one `useSolve` call. The viewer gets the currently selected
 * solution (undefined until the table/store picks one) and the current inputs (§8).
 *
 * Startup share-link handling (rule d, §8) lives in `AppBody` below, not here, so it runs
 * regardless of which mode is on screen.
 */
/** App-owned malformed-share banner state. `seq` increments on every distinct failed
 * decode so a repeat error is always a genuinely new value — relying on a boolean would
 * let React bail out of a same-value setState and silently swallow the second banner. */
type ShareDecodeError = { message: string; seq: number }

/**
 * Case design layout (tasks W4–W7, §8): left panel is `CaseInputPanel`; the centre holds
 * `CaseNotices` (the four empty/no-fit states) above `CaseViewer3D`; the bottom holds
 * `CandidateTable` and `CandidateCompare`. `onOpenLimits`/`onSwitchToSearch`/
 * `onSwitchToFixed` route `CaseNotices`'s buttons into `CaseInputPanel`'s real
 * disclosure/tab state — both now live in `useCaseStore` (`limitsOpen`, `inputs.sizing.kind`)
 * so this task can reach them without importing `CaseInputPanel`'s internals (task W7,
 * controller addition; W5 left local fallbacks for exactly this wiring — see
 * task-W5-report.md).
 */
function CaseAppBody() {
  const { data, error, isCurrent, isLongRunning } = useCaseDesign()
  const sizingKind = useCaseStore((s) => s.inputs.sizing.kind)
  const selectedKey = useCaseStore((s) => s.selectedKey)
  const product = useCaseStore((s) => s.inputs.product)
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const setLimitsOpen = useCaseStore((s) => s.setLimitsOpen)
  const selectedCandidate = data?.candidates.find((c) => c.candidate_key === selectedKey)
  const inputs = useCaseStore(s => s.inputs)
  const settings = useCaseStore(s => s.vehicleLoad)
  const setSettings = useCaseStore(s => s.setVehicleLoad)
  const palletSolutionKey = useCaseStore(s => s.palletSolutionKey)
  const unitSystem = useAppStore(s => s.unitSystem)
  // Phase 6 (spec §1.2 P-C1): the candidate table's current top-5 rows and active-sort
  // label, reported up via `CandidateTable`'s `onVisibleChange` so `ShippingPanel`'s "Quote
  // shipping for top 5" quotes exactly what's at the top of the table right now.
  const [topShippingCandidates, setTopShippingCandidates] = useState<CandidateV3[]>([])
  const [shippingSortLabel, setShippingSortLabel] = useState('Rank')
  // Candidate summaries omit footprint dimensions. Resolve real slice-1 solutions;
  // share the exact W6 cache keys rather than guessing an envelope from the summary.
  const candidates = useMemo(() => {
    const rows = settings?.rank_by_vehicle ? data?.candidates ?? [] : selectedCandidate ? [selectedCandidate] : []
    return [...new Map(rows.map(c => [c.candidate_key, c])).values()].sort((a, b) => Number(b.candidate_key === selectedKey) - Number(a.candidate_key === selectedKey))
  }, [data, selectedCandidate, settings?.rank_by_vehicle, selectedKey])
  const palletQueries = useQueries({ queries: candidates.map(candidate => {
    const palletInputs = { schema_version: 1 as const, mode: 'single_sku_case' as const, case: candidate.pallet_case, pallet: inputs.pallet, constraints: inputs.constraints }
    return { queryKey: ['case-pallet-solve', candidate.candidate_key, stableKey({ pallet_case: candidate.pallet_case, pallet: inputs.pallet, constraints: inputs.constraints })], queryFn: ({ signal }: { signal: AbortSignal }) => solveRequest(palletInputs, signal), enabled: !!settings && isCurrent, staleTime: Infinity }
  }) })
  const loadsKey = JSON.stringify(candidates.flatMap((candidate, index) => {
    const solutions = palletQueries[index]?.data?.solutions
    const key = candidate.candidate_key === selectedKey ? palletSolutionKey ?? candidate.pallet.solution_key : candidate.pallet.solution_key
    const solution = solutions?.find(s => s.solution_key === key) ?? solutions?.[0]
    return solution ? [unitLoadFromSolution(candidate.candidate_key, solution, inputs.pallet, solution.cases_per_pallet * candidate.units_per_case)] : []
  }))
  const loads = useMemo<UnitLoad[]>(() => JSON.parse(loadsKey), [loadsKey])
  const vehicle = useVehicleRanking(settings, loads, isCurrent && (!settings || loads.length === candidates.length), setSettings, stableKey({ unitSystem, selectedKey, palletSolutionKey }))

  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1 className="app-title">Pallet Optimizer</h1>
        <ModeSwitch />
        <TopBar result={undefined} isCurrent={vehicle.current} />
      </header>
      <aside className="app-left-panel">
        <CaseInputPanel designError={error} />
      </aside>
      <main className="app-centre">
        <CaseNotices
          result={data}
          error={error}
          mode={sizingKind}
          onSwitchToSearch={() => patchInputs({ sizing: { kind: 'search', counts: [12] } })}
          onSwitchToFixed={() =>
            patchInputs({ sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 100, width: 100, height: 100 } } })
          }
          onOpenLimits={() => setLimitsOpen(true)}
        />
        <LongSearchNotice show={isLongRunning} />
        <CaseViewer3D candidate={selectedCandidate} product={product} caseSpec={caseSpec} isCurrent={isCurrent} vehicleQuery={vehicle.query} />
        {data && <CandidateCompare result={data} />}
      </main>
      <footer className="app-bottom">
        <RankByVehicleSwitch settings={settings} onChange={setSettings} error={vehicle.rankError} />
        {data && (
          <CandidateTable
            result={data}
            isCurrent={isCurrent}
            vehicleRanking={settings?.rank_by_vehicle && vehicle.query.isCurrent ? vehicle.query.data : undefined}
            vehicleLoads={loads}
            vehicleSettings={settings}
            onVisibleChange={(visible, sortLabel) => {
              setTopShippingCandidates(visible.slice(0, 5))
              setShippingSortLabel(sortLabel)
            }}
          />
        )}
        {data && <ShippingPanel candidate={selectedCandidate} topCandidates={topShippingCandidates} sortLabel={shippingSortLabel} unitSystem={unitSystem} />}
      </footer>
    </div>
  )
}

function PalletAppBody({
  shareDecodeError,
  onDismissShareError,
}: {
  shareDecodeError: ShareDecodeError | null
  onDismissShareError: () => void
}) {
  const { data, isFetching, error, isCurrent } = useSolve()
  const inputs = useAppStore((s) => s.inputs)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const selectedSolution = data?.solutions.find((s) => s.solution_key === selectedKey)
  const settings = useAppStore(s => s.vehicleLoad)
  const setSettings = useAppStore(s => s.setVehicleLoad)
  const view = useAppStore(s => s.palletView)
  const setView = useAppStore(s => s.setPalletView)
  const unitSystem = useAppStore(s => s.unitSystem)
  const familyFilter = useAppStore(s => s.familyFilter)
  // Phase 6 (spec §1.3): the Pallet tool's freight panel quotes the selected solution x this
  // count, a plain local control (not persisted — mirrors the case designer's shipping panel
  // not persisting hazmat, task 13) defaulting to 1 per spec §1.3 "Handling units".
  const [palletCount, setPalletCount] = useState(1)
  const loads = useMemo(() => {
    const rows = settings?.rank_by_vehicle ? data?.solutions.filter(s => familyFilter.length === 0 || familyFilter.includes(s.family)) ?? [] : selectedSolution ? [selectedSolution] : []
    return [...new Map(rows.map(s => [s.solution_key, s])).values()].sort((a, b) => Number(b.solution_key === selectedKey) - Number(a.solution_key === selectedKey)).map(s => unitLoadFromSolution(s.solution_key, s, inputs.pallet, s.cases_per_pallet))
  }, [data, familyFilter, settings?.rank_by_vehicle, selectedSolution, selectedKey, inputs.pallet])
  const vehicle = useVehicleRanking(settings, loads, isCurrent, setSettings, stableKey({ unitSystem, selectedKey }))

  // Results live region (review Important #4): announces "Solving…" while an auto-solve
  // is in flight, and the arrangement count/no-fit message once a *current* (non-
  // placeholder) result lands — never for a stale keepPreviousData result shown while a
  // newer solve is still running, which would repeat a count that no longer applies.
  const liveMessage = isFetching
    ? 'Solving…'
    : isCurrent && data
      ? data.solutions.length > 0
        ? `${data.solutions.length} arrangements found`
        : 'No arrangement fits — see the reasons above.'
      : ''

  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1 className="app-title">Pallet Optimizer</h1>
        <ModeSwitch />
        <TopBar result={data} isCurrent={vehicle.current} shareDecodeError={shareDecodeError} onDismissShareError={onDismissShareError} />
      </header>
      <aside className="app-left-panel">
        <InputPanel />
      </aside>
      <main className="app-centre">
        <Notices result={data} error={error} />
        {data && <CompareStrip result={data} />}
        <p role="status" aria-live="polite" data-testid="solve-live-region">
          {liveMessage}
        </p>
        <div role="group" aria-label="Pallet view">
          <button type="button" aria-pressed={view === 'pallet'} onClick={() => setView('pallet')}>On pallet</button>
          <button type="button" aria-pressed={view === 'vehicle'} onClick={() => setView('vehicle')}>On vehicle</button>
        </div>
        {view === 'vehicle' ? <VehicleViewer3D solution={selectedSolution} inputs={inputs} settings={settings} onSettingsChange={setSettings} unitSystem={unitSystem} isCurrent={isCurrent} vehicleQuery={vehicle.query} /> : <Viewer3D solution={selectedSolution} inputs={inputs} />}
      </main>
      <footer className="app-bottom">
        <RankByVehicleSwitch settings={settings} onChange={setSettings} error={vehicle.rankError} />
        {data && <SolutionTable result={data} isCurrent={isCurrent} vehicleRanking={settings?.rank_by_vehicle && vehicle.query.isCurrent ? vehicle.query.data : undefined} vehicleLoads={loads} vehicleSettings={settings} />}
        {selectedSolution && (
          <>
            <div className="field freight-pallet-count">
              <label htmlFor="freight-pallet-count">Pallets to ship</label>
              <input
                id="freight-pallet-count"
                type="number"
                min={1}
                max={2000}
                value={palletCount}
                onChange={(e) => {
                  const n = Math.round(Number(e.target.value))
                  if (Number.isFinite(n) && n >= 1) setPalletCount(n)
                }}
              />
            </div>
            <FreightPanel
              tool="pallet"
              handlingUnits={[palletHandlingUnit(selectedSolution.solution_key, selectedSolution, inputs.pallet, palletCount)]}
              parcelPackages={palletParcelPackages(inputs.case, selectedSolution.cases_per_pallet * palletCount)}
              totalUnits={selectedSolution.cases_per_pallet * palletCount}
            />
          </>
        )}
      </footer>
    </div>
  )
}

/**
 * Mixed-pallet layout (task W6, §8): own header row (`ModeSwitch`/`TopBar`, same shape as
 * `CaseAppBody`/`PalletAppBody`), one `useMixedPallet()` call, body delegated to `MixedTool`
 * (grid + pallet/limits + results + viewer + legend + build list).
 */
function MixedAppBody() {
  const { data, isCurrent } = useMixedPallet(true)
  // R35/W-I2: "there is at least one build in the current result" — the same gate shape as
  // the Pallet branch's `hasSelection`, computed here (not inside `TopBar`/`MixedActions`)
  // because `data` only exists at this call site's `useMixedPallet()` hook.
  const hasBuild = (data?.builds.length ?? 0) > 0
  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1 className="app-title">Pallet Optimizer</h1>
        <ModeSwitch />
        <TopBar result={undefined} isCurrent={isCurrent} hasBuild={hasBuild} />
      </header>
      <MixedTool />
    </div>
  )
}

/** Dispatch-point 1 (spec §8, A-C2): an exhaustive `schema_version -> mode` map with a
 * TypeScript `never` check, replacing the old `if/else` that silently sent every non-1
 * payload down the pallet branch (the bug that once "ignored v2"). A payload whose version
 * isn't a key here can't reach this map at all — `decodeShare`'s zod `discriminatedUnion`
 * already rejects any `schema_version` outside 1-4 as 'malformed' before `handleHash` ever
 * sees it, so the `never` branch below is a compile-time guard against a *future* schema
 * version being added to `SharePayload` without a matching dispatch entry, not a runtime path. */
const SCHEMA_VERSION_MODE: Record<SharePayload['schema_version'], 'pallet' | 'case' | 'mixed'> = {
  1: 'pallet',
  2: 'case',
  3: 'case',
  4: 'mixed',
}

/**
 * Mode dispatcher (task W4, §8): reads `mode` and renders the matching body — so the
 * *other* mode's auto-solve query never runs in the background while that mode isn't
 * shown. Also owns the startup/`hashchange` share-link handling (task W7, controller
 * addition): this previously lived inside `PalletAppBody`, so a share hash never got
 * processed when the app happened to be in Case mode (W2 review ⚠️, "App.tsx enterShared
 * ignores v2"). Living here instead — a component that's always mounted regardless of
 * mode — fixes both that gap and the v2 case: a v2 hash switches to Case mode and loads
 * `useCaseStore` via `loadFromShare`; a v1 hash switches to Pallet mode as before; a v4
 * hash (task W6) switches to Mixed mode and loads `useMixedStore`.
 */
function AppBody() {
  const mode = useAppStore((s) => s.mode)
  const [shareDecodeError, setShareDecodeError] = useState<ShareDecodeError | null>(null)

  useEffect(() => {
    function handleHash() {
      const result = decodeShare(window.location.hash)
      if (result.ok) {
        setShareDecodeError(null)
        const targetMode = SCHEMA_VERSION_MODE[result.payload.schema_version]
        switch (targetMode) {
          case 'case':
            useAppStore.getState().setMode('case')
            // Fix round 1, gap #3 (spec §8 payload includes `unit_system`): apply the
            // shared tab's display units the same way v1's `enterShared` already does
            // (store.ts:115) — `unitSystem` lives on `useAppStore` for both modes, so a
            // freshly opened v2/v3 link must not silently stay at this tab's own default.
            useAppStore.getState().setUnitSystem(result.payload.unit_system)
            useCaseStore.getState().loadFromShare(result.payload as SharePayloadV2 | SharePayloadV3)
            break
          case 'mixed':
            useAppStore.getState().setMode('mixed')
            useAppStore.getState().setUnitSystem(result.payload.unit_system)
            useMixedStore.getState().loadFromShare(result.payload as SharePayloadV4)
            break
          case 'pallet':
            useAppStore.getState().setMode('pallet')
            useAppStore.getState().enterShared(result.payload as SharePayloadV1)
            break
          default: {
            const unreachable: never = targetMode
            throw new Error(`Unhandled share target mode: ${String(unreachable)}`)
          }
        }
        return
      }
      if (result.error === 'malformed') {
        setShareDecodeError((prev) => ({
          message: "This share link couldn't be read, so a new project was opened.",
          seq: (prev?.seq ?? 0) + 1,
        }))
        const u = useAppStore.getState().unitSystem
        useAppStore.getState().setMode('pallet')
        useAppStore.getState().newProject(u, defaultPalletForUnit(u))
      }
    }
    handleHash()
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])

  const clearShareError = () => setShareDecodeError(null)

  if (mode === 'case') return <CaseAppBody />
  if (mode === 'mixed') return <MixedAppBody />
  return <PalletAppBody shareDecodeError={shareDecodeError} onDismissShareError={clearShareError} />
}

function App() {
  // Created per mount (not module-level) so each `<App />` instance — and each test
  // render — gets its own cache; the production entry point mounts App exactly once.
  //
  // `retry` (bug fix round 1, bug 2): react-query's own default retries every failure —
  // including a permanent 4xx validation error, e.g. a 422 over a cap — 3 times with
  // exponential backoff (~1s + 2s + 4s). That turns an already-rejected request into a
  // ~7s delay plus 3 extra failed network calls before the inline error ever renders.
  // A 4xx is never going to succeed on retry, so give up immediately for those; keep the
  // existing default (up to 3 retries) for network errors and 5xx, which can be
  // transient. None of `useSolve`/`useCaseDesign`/`useVehicleLoad`/`useVehicleRanking`
  // set a per-query `retry`, so this one shared default governs all of them.
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: {
      queries: {
        retry: (failureCount, error) => {
          if (error instanceof ApiError && error.status >= 400 && error.status <= 499) return false
          return failureCount < 3
        },
      },
    },
  }))
  return (
    <QueryClientProvider client={queryClient}>
      <AppBody />
      <CarriersDialog />
    </QueryClientProvider>
  )
}

export default App
