import { useEffect, useRef, useState } from 'react'
import { ApiError, createProject, downloadReport, getProject, updateProject } from '../lib/api.ts'
import { encodeShare } from '../lib/share.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'
import type { PalletLike } from '../lib/defaults.ts'
import { useAppStore } from '../state/store.ts'
import type { AppState } from '../state/store.ts'
import type { SolveResult, UnitSystem } from '../lib/schema.ts'
import { captureCanvasPng } from './Viewer3D.tsx'
import { ProjectsDialog } from './ProjectsDialog.tsx'

/** New-project pallet default (rule a): GMA for imperial, EUR-1 for metric, from FALLBACK_PALLETS. */
export function defaultPalletForUnit(u: UnitSystem): PalletLike {
  return u === 'imperial' ? FALLBACK_PALLETS[0]! : FALLBACK_PALLETS[1]!
}

/** Clears the `#s=…` share hash without a `hashchange` event (replaceState doesn't fire one). */
function clearHash() {
  window.history.replaceState(null, '', window.location.pathname + window.location.search)
}

function triggerDownload(href: string, filename: string) {
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
}

type ConflictState = { currentVersion: number | undefined }

/**
 * Top bar (§6, §8): project name, New/Open/Save with optimistic concurrency, Share link,
 * PDF/PNG export and the unit toggle. `result` is the latest solve result (for the
 * share payload's `solver_version` and to gate Share/PDF/PNG on a real selection).
 * `shareDecodeError` is set by App when the startup hash failed to decode.
 */
export function TopBar({ result, shareDecodeError }: { result: SolveResult | undefined; shareDecodeError?: boolean }) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const setUnitSystem = useAppStore((s) => s.setUnitSystem)
  const inputs = useAppStore((s) => s.inputs)
  const project = useAppStore((s) => s.project)
  const projectName = useAppStore((s) => s.projectName)
  const setProjectName = useAppStore((s) => s.setProjectName)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const select = useAppStore((s) => s.select)
  const readOnly = useAppStore((s) => s.readOnly)
  const shared = useAppStore((s) => s.shared)
  const loadProject = useAppStore((s) => s.loadProject)
  const newProject = useAppStore((s) => s.newProject)
  const exitShared = useAppStore((s) => s.exitShared)

  const [toast, setToast] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [conflict, setConflict] = useState<ConflictState | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [sharedNotices, setSharedNotices] = useState<string[]>([])

  const evaluatedSharedRef = useRef<AppState['shared']>(null)

  // Evaluated once per shared session, after the first solve result arrives (rule e):
  // solver-version drift and a `sel` that doesn't match any current solution.
  useEffect(() => {
    if (!result || !shared) return
    if (evaluatedSharedRef.current === shared) return
    evaluatedSharedRef.current = shared
    const notices: string[] = []
    if (shared.solverVersion !== result.solver_version) {
      notices.push(`This link was made with solver v${shared.solverVersion}; results may differ slightly.`)
    }
    if (shared.requestedSel !== null && !result.solutions.some((s) => s.solution_key === shared.requestedSel)) {
      const top = result.solutions[0]
      if (top) select(top.solution_key)
      notices.push('The shared arrangement is no longer available, so the best arrangement is shown.')
    }
    if (notices.length > 0) setSharedNotices(notices)
  }, [result, shared, select])

  const hasSelection = selectedKey !== null

  function handleNew() {
    newProject(unitSystem, defaultPalletForUnit(unitSystem))
    clearHash()
    setSharedNotices([])
    setErrorMsg(null)
    setConflict(null)
    setToast(null)
  }

  async function handleOpenProject(id: string) {
    const p = await getProject(id)
    loadProject(p)
    setDialogOpen(false)
  }

  async function handleSave() {
    setErrorMsg(null)
    setConflict(null)
    try {
      if (!project) {
        const created = await createProject({ name: projectName, unit_system: unitSystem, inputs, selected_solution_key: selectedKey })
        loadProject(created)
      } else {
        const updated = await updateProject(project.id, {
          name: projectName,
          unit_system: unitSystem,
          inputs,
          selected_solution_key: selectedKey,
          version: project.version,
        })
        loadProject(updated)
      }
      setToast('Saved')
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const body = e.body as { current_version?: number } | null
        setConflict({ currentVersion: body?.current_version })
        return
      }
      setErrorMsg(e instanceof Error ? e.message : 'Save failed')
    }
  }

  async function handleReloadConflict() {
    if (!project) return
    const p = await getProject(project.id)
    loadProject(p)
    setConflict(null)
  }

  async function handleSaveAsCopy() {
    const created = await createProject({
      name: `${projectName} (copy)`,
      unit_system: unitSystem,
      inputs,
      selected_solution_key: selectedKey,
    })
    loadProject(created)
    setConflict(null)
  }

  async function handleShare() {
    if (!result) return
    const hash = encodeShare({
      schema_version: 1,
      solver_version: result.solver_version,
      unit_system: unitSystem,
      inputs,
      sel: selectedKey,
    })
    await navigator.clipboard.writeText(window.location.origin + window.location.pathname + hash)
    setToast('Link copied')
  }

  async function handleDuplicate() {
    const created = await createProject({
      name: 'Copy of shared view',
      unit_system: unitSystem,
      inputs,
      selected_solution_key: selectedKey,
    })
    exitShared()
    clearHash()
    loadProject(created)
    setSharedNotices([])
  }

  async function handlePdf() {
    if (!selectedKey) return
    setErrorMsg(null)
    try {
      const blob = await downloadReport({
        project_name: projectName,
        unit_system: unitSystem,
        inputs,
        solution_key: selectedKey,
        snapshot_png_base64: captureCanvasPng() ?? undefined,
      })
      const url = URL.createObjectURL(blob)
      triggerDownload(url, 'pallet-report.pdf')
      URL.revokeObjectURL(url)
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'PDF export failed')
    }
  }

  function handlePng() {
    const dataUrl = captureCanvasPng()
    if (!dataUrl) return
    triggerDownload(dataUrl, 'pallet.png')
  }

  return (
    <div className="top-bar">
      <div className="top-bar-row">
        <input aria-label="Project name" value={projectName} disabled={readOnly} onChange={(e) => setProjectName(e.target.value)} />
        <button type="button" onClick={handleNew}>
          New
        </button>
        <button type="button" onClick={() => setDialogOpen(true)}>
          Open
        </button>
        <button type="button" onClick={handleSave} disabled={readOnly}>
          Save
        </button>
        <button type="button" onClick={handleShare} disabled={!hasSelection}>
          Share link
        </button>
        <button type="button" onClick={handlePdf} disabled={!hasSelection}>
          PDF
        </button>
        <button type="button" onClick={handlePng} disabled={!hasSelection}>
          PNG
        </button>
        <div className="unit-toggle" role="group" aria-label="Units">
          <button type="button" aria-pressed={unitSystem === 'imperial'} onClick={() => setUnitSystem('imperial')}>
            Imperial
          </button>
          <button type="button" aria-pressed={unitSystem === 'metric'} onClick={() => setUnitSystem('metric')}>
            Metric
          </button>
        </div>
      </div>

      {toast && <p role="status">{toast}</p>}
      {errorMsg && <p role="alert">{errorMsg}</p>}
      {shareDecodeError && <p role="alert">This share link couldn't be read, so a new project was opened.</p>}
      {conflict && (
        <div role="alert" className="top-bar-conflict">
          <p>This project was changed in another tab.</p>
          <button type="button" onClick={handleReloadConflict}>
            Reload
          </button>
          <button type="button" onClick={handleSaveAsCopy}>
            Save as copy
          </button>
        </div>
      )}
      {shared && (
        <div role="status" className="top-bar-shared">
          <p>Shared view — Duplicate to edit</p>
          <button type="button" onClick={handleDuplicate}>
            Duplicate
          </button>
        </div>
      )}
      {sharedNotices.map((n) => (
        <p key={n} role="status">
          {n}
        </p>
      ))}

      {dialogOpen && <ProjectsDialog onClose={() => setDialogOpen(false)} onOpenProject={handleOpenProject} />}
    </div>
  )
}
