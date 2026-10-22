import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { InputPanel } from './components/InputPanel.tsx'
import { SolutionTable } from './components/SolutionTable.tsx'
import { CompareStrip } from './components/CompareStrip.tsx'
import { Notices } from './components/Notices.tsx'
import { Viewer3D } from './components/Viewer3D.tsx'
import { useSolve } from './lib/useSolve.ts'
import { useAppStore } from './state/store.ts'
import './App.css'

const queryClient = new QueryClient()

/**
 * Centre/bottom area: notices, compare strip and the 3D viewer sit above the solution
 * table, all driven by the one `useSolve` call. The viewer gets the currently selected
 * solution (undefined until the table/store picks one) and the current inputs (§8).
 */
function AppBody() {
  const { data, isFetching, error } = useSolve()
  const inputs = useAppStore((s) => s.inputs)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const selectedSolution = data?.solutions.find((s) => s.solution_key === selectedKey)
  return (
    <div className="app-layout">
      <header className="app-topbar">
        <h1>Pallet Optimizer</h1>
      </header>
      <aside className="app-left-panel">
        <InputPanel />
      </aside>
      <main className="app-centre">
        <Notices result={data} error={error} />
        {data && <CompareStrip result={data} />}
        {isFetching && !data && <p>Solving…</p>}
        <Viewer3D solution={selectedSolution} inputs={inputs} />
      </main>
      <footer className="app-bottom">{data && <SolutionTable result={data} />}</footer>
    </div>
  )
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppBody />
    </QueryClientProvider>
  )
}

export default App
