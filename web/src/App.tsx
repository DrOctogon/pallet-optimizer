import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { InputPanel } from './components/InputPanel.tsx'
import { useSolve } from './lib/useSolve.ts'
import './App.css'

const queryClient = new QueryClient()

/**
 * Minimal placeholder consumer of `useSolve` so the debounced auto-solve request is
 * actually issued from the running app. The 3D viewer and solution table (later
 * tasks) replace this with real rendering of `data.solutions`.
 */
function SolveStatus() {
  const { data, isFetching, error, enabled } = useSolve()
  if (!enabled) return null
  if (error) return <p role="alert">{error.message}</p>
  if (isFetching && !data) return <p>Solving…</p>
  if (data) return <p>{data.solutions.length} solution(s)</p>
  return null
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <div className="app-layout">
        <header className="app-topbar">
          <h1>Pallet Optimizer</h1>
        </header>
        <aside className="app-left-panel">
          <InputPanel />
        </aside>
        <main className="app-centre">
          <SolveStatus />
        </main>
        <footer className="app-bottom" />
      </div>
    </QueryClientProvider>
  )
}

export default App
