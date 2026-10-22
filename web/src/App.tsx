import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { InputPanel } from './components/InputPanel.tsx'
import { SolutionTable } from './components/SolutionTable.tsx'
import { CompareStrip } from './components/CompareStrip.tsx'
import { Notices } from './components/Notices.tsx'
import { useSolve } from './lib/useSolve.ts'
import './App.css'

const queryClient = new QueryClient()

/**
 * Centre/bottom area: notices, compare strip and the 3D viewer slot (Task 21 fills
 * `#viewer-slot`) sit above the solution table, all driven by the one `useSolve` call.
 */
function AppBody() {
  const { data, isFetching, error } = useSolve()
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
        <div id="viewer-slot" />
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
