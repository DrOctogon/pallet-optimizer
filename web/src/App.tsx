import { useEffect, useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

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
import { CandidateCompare } from './components/case/CandidateCompare.tsx'
import { CaseViewer3D } from './components/case/CaseViewer3D.tsx'
import type { CaseDesignResult } from './lib/caseSchema.ts'
import { useSolve } from './lib/useSolve.ts'
import { useCaseDesign } from './lib/useCaseDesign.ts'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { decodeShare } from './lib/share.ts'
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
  const { data, error, isCurrent } = useCaseDesign()
  const sizingKind = useCaseStore((s) => s.inputs.sizing.kind)
  const selectedKey = useCaseStore((s) => s.selectedKey)
  const product = useCaseStore((s) => s.inputs.product)
  const caseSpec = useCaseStore((s) => s.inputs.case)
  const patchInputs = useCaseStore((s) => s.patchInputs)
  const setLimitsOpen = useCaseStore((s) => s.setLimitsOpen)
  const selectedCandidate = data?.candidates.find((c) => c.candidate_key === selectedKey)
  // W2: `data` is now a `CaseDesignResultV3` (designCases/useCaseDesign send/return v3); the
  // §5.4 candidate fields are a strict superset of v2's, but `schema_version`/`meta.reason`
  // differ, so TS needs this cast until CaseNotices/CandidateTable/CandidateCompare (W5) take
  // v3 props directly. No runtime behaviour change — same object, just re-typed for these
  // still-v2-typed components.
  const dataAsV2 = data as unknown as CaseDesignResult | undefined

  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1 className="app-title">Pallet Optimizer</h1>
        <ModeSwitch />
        <TopBar result={undefined} isCurrent={isCurrent} />
      </header>
      <aside className="app-left-panel">
        <CaseInputPanel designError={error} />
      </aside>
      <main className="app-centre">
        <CaseNotices
          result={dataAsV2}
          error={error}
          mode={sizingKind}
          onSwitchToSearch={() => patchInputs({ sizing: { kind: 'search', counts: [12] } })}
          onSwitchToFixed={() =>
            patchInputs({ sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 100, width: 100, height: 100 } } })
          }
          onOpenLimits={() => setLimitsOpen(true)}
        />
        <CaseViewer3D candidate={selectedCandidate} product={product} caseSpec={caseSpec} isCurrent={isCurrent} />
        {dataAsV2 && <CandidateCompare result={dataAsV2} />}
      </main>
      <footer className="app-bottom">{dataAsV2 && <CandidateTable result={dataAsV2} isCurrent={isCurrent} />}</footer>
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
        <TopBar result={data} isCurrent={isCurrent} shareDecodeError={shareDecodeError} onDismissShareError={onDismissShareError} />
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
        <Viewer3D solution={selectedSolution} inputs={inputs} />
      </main>
      <footer className="app-bottom">{data && <SolutionTable result={data} isCurrent={isCurrent} />}</footer>
    </div>
  )
}

/**
 * Mode dispatcher (task W4, §8): reads `mode` and renders the matching body — so the
 * *other* mode's auto-solve query never runs in the background while that mode isn't
 * shown. Also owns the startup/`hashchange` share-link handling (task W7, controller
 * addition): this previously lived inside `PalletAppBody`, so a share hash never got
 * processed when the app happened to be in Case mode (W2 review ⚠️, "App.tsx enterShared
 * ignores v2"). Living here instead — a component that's always mounted regardless of
 * mode — fixes both that gap and the v2 case: a v2 hash switches to Case mode and loads
 * `useCaseStore` via `loadFromShare`; a v1 hash switches to Pallet mode as before.
 */
function AppBody() {
  const mode = useAppStore((s) => s.mode)
  const [shareDecodeError, setShareDecodeError] = useState<ShareDecodeError | null>(null)

  useEffect(() => {
    function handleHash() {
      const result = decodeShare(window.location.hash)
      if (result.ok) {
        setShareDecodeError(null)
        if (result.payload.schema_version === 2 || result.payload.schema_version === 3) {
          useAppStore.getState().setMode('case')
          // Fix round 1, gap #3 (spec §8 payload includes `unit_system`): apply the
          // shared tab's display units the same way v1's `enterShared` already does
          // (store.ts:115) — `unitSystem` lives on `useAppStore` for both modes, so a
          // freshly opened v2/v3 link must not silently stay at this tab's own default.
          useAppStore.getState().setUnitSystem(result.payload.unit_system)
          useCaseStore.getState().loadFromShare(result.payload)
        } else {
          useAppStore.getState().setMode('pallet')
          useAppStore.getState().enterShared(result.payload)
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
  return <PalletAppBody shareDecodeError={shareDecodeError} onDismissShareError={clearShareError} />
}

function App() {
  // Created per mount (not module-level) so each `<App />` instance — and each test
  // render — gets its own cache; the production entry point mounts App exactly once.
  const [queryClient] = useState(() => new QueryClient())
  return (
    <QueryClientProvider client={queryClient}>
      <AppBody />
    </QueryClientProvider>
  )
}

export default App
