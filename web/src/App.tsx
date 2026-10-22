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
import { useSolve } from './lib/useSolve.ts'
import { useCaseDesign } from './lib/useCaseDesign.ts'
import { useAppStore } from './state/store.ts'
import { decodeShare } from './lib/share.ts'
import './App.css'

/**
 * Centre/bottom area: notices, compare strip and the 3D viewer sit above the solution
 * table, all driven by the one `useSolve` call. The viewer gets the currently selected
 * solution (undefined until the table/store picks one) and the current inputs (§8).
 *
 * Startup share-link handling (rule d, §8): read `location.hash` once on mount and again
 * on every `hashchange` (our own `history.replaceState` calls — New, Duplicate, Share —
 * never fire that event, so they can't re-trigger this). A valid `#s=…` hash enters
 * read-only shared mode; a malformed one shows a banner and falls back to a new project;
 * no hash is the normal startup state and does nothing.
 */
/** App-owned malformed-share banner state. `seq` increments on every distinct failed
 * decode so a repeat error is always a genuinely new value — relying on a boolean would
 * let React bail out of a same-value setState and silently swallow the second banner. */
type ShareDecodeError = { message: string; seq: number }

/**
 * Case design layout (task W4, §8): left panel is `CaseInputPanel`; centre and bottom
 * are placeholder slots for W5 (candidate table, notices, compare) and W6 (3D viewer) to
 * fill in later — this task only wires the shell and the input panel's own 422 handling,
 * and must not import from the W5/W6/W7 component files.
 */
function CaseAppBody() {
  const { error } = useCaseDesign()
  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1 className="app-title">Pallet Optimizer</h1>
        <ModeSwitch />
      </header>
      <aside className="app-left-panel">
        <CaseInputPanel designError={error} />
      </aside>
      <main className="app-centre">
        <div data-slot="notices" />
        <div data-slot="viewer" />
      </main>
      <footer className="app-bottom">
        <div data-slot="candidates" />
      </footer>
    </div>
  )
}

function PalletAppBody() {
  const { data, isFetching, error, isCurrent } = useSolve()
  const inputs = useAppStore((s) => s.inputs)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const selectedSolution = data?.solutions.find((s) => s.solution_key === selectedKey)
  const [shareDecodeError, setShareDecodeError] = useState<ShareDecodeError | null>(null)

  useEffect(() => {
    function handleHash() {
      const result = decodeShare(window.location.hash)
      if (result.ok) {
        setShareDecodeError(null)
        useAppStore.getState().enterShared(result.payload)
        return
      }
      if (result.error === 'malformed') {
        setShareDecodeError((prev) => ({
          message: "This share link couldn't be read, so a new project was opened.",
          seq: (prev?.seq ?? 0) + 1,
        }))
        const u = useAppStore.getState().unitSystem
        useAppStore.getState().newProject(u, defaultPalletForUnit(u))
      }
    }
    handleHash()
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])

  const clearShareError = () => setShareDecodeError(null)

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
        <TopBar result={data} isCurrent={isCurrent} shareDecodeError={shareDecodeError} onDismissShareError={clearShareError} />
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
 * Mode dispatcher (task W4, §8): doesn't itself call `useSolve`/`useCaseDesign` — it only
 * reads `mode` and renders the matching body — so the *other* mode's auto-solve query
 * never runs in the background while that mode isn't shown.
 */
function AppBody() {
  const mode = useAppStore((s) => s.mode)
  if (mode === 'case') return <CaseAppBody />
  return <PalletAppBody />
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
