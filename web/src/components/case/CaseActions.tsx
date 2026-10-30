import { useEffect, useRef, useState } from 'react'
import { useCaseStore } from '../../state/caseStore.ts'
import { useAppStore } from '../../state/store.ts'
import { useShippingStore } from '../../state/shippingStore.ts'
import type { CaseStoreState } from '../../state/caseStore.ts'
import { encodeShare, shareTooLong } from '../../lib/share.ts'
import type { SharePayloadV3 } from '../../lib/share.ts'
import { caseReportPdf } from '../../lib/caseApi.ts'
import { ApiError, createProject, getProject, updateProject } from '../../lib/api.ts'
import { dispatchProjectLoad } from '../../lib/projectDispatch.ts'
import { ProjectsDialog } from '../ProjectsDialog.tsx'
import { clearHash } from '../TopBar.tsx'
import { MyCasesDialog } from './MyCasesDialog.tsx'
import { UnitToggle } from '../UnitToggle.tsx'
import { triggerDownload } from '../../lib/download.ts'

type ConflictState = { currentVersion: number | undefined }

/** The v3 share payload (spec §9 Wire Formats: "Case Designer always writes v3") for the
 * case design currently in `useCaseStore`. */
function buildSharePayload(s: CaseStoreState, unitSystem: 'imperial' | 'metric'): SharePayloadV3 {
  return {
    schema_version: 3,
    unit_system: unitSystem,
    inputs: s.inputs,
    candidate_key: s.selectedKey,
    view: s.view,
    pallet_solution_key: s.palletSolutionKey,
    vehicle_load: s.vehicleLoad,
  }
}

/**
 * Case Designer top-bar actions (task W7, §8): Share (v2 payload, with the too-long
 * fallback), PDF (`caseReportPdf`), Save/Open (the same optimistic-concurrency flow as
 * slice 1's `TopBar`, over `useCaseStore`'s project identity) and a "My cases" button that
 * opens `MyCasesDialog`. Share and PDF are disabled when `!isCurrent` or there's no
 * selected candidate — mirrors slice 1's `hasSelection` gate on Share/PDF/PNG.
 */
export function CaseActions({ isCurrent = true }: { isCurrent?: boolean } = {}) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const inputs = useCaseStore((s) => s.inputs)
  const selectedKey = useCaseStore((s) => s.selectedKey)
  const view = useCaseStore((s) => s.view)
  const palletSolutionKey = useCaseStore((s) => s.palletSolutionKey)
  const vehicleLoad = useCaseStore((s) => s.vehicleLoad)
  const project = useCaseStore((s) => s.project)
  const projectName = useCaseStore((s) => s.projectName)
  const setProjectName = useCaseStore((s) => s.setProjectName)
  const loadProject = useCaseStore((s) => s.loadProject)
  const reset = useCaseStore((s) => s.reset)

  const [toast, setToast] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [conflict, setConflict] = useState<ConflictState | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [myCasesOpen, setMyCasesOpen] = useState(false)
  const [shareTooLongFlag, setShareTooLongFlag] = useState(false)

  const openButtonRef = useRef<HTMLButtonElement>(null)
  const myCasesButtonRef = useRef<HTMLButtonElement>(null)
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current)
    }
  }, [])

  function showToast(message: string) {
    if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current)
    setToast(message)
    toastTimerRef.current = setTimeout(() => {
      setToast(null)
      toastTimerRef.current = null
    }, 4000)
  }

  const hasSelection = selectedKey !== null
  const shareOrPdfDisabled = !isCurrent || !hasSelection

  function closeDialog() {
    setDialogOpen(false)
    openButtonRef.current?.focus()
  }

  function closeMyCases() {
    setMyCasesOpen(false)
    myCasesButtonRef.current?.focus()
  }

  async function runAction(label: string, fn: () => Promise<void>) {
    setErrorMsg(null)
    try {
      await fn()
    } catch (e) {
      const detail = e instanceof Error ? e.message : 'unknown error'
      setErrorMsg(`${label} (${detail})`)
    }
  }

  function handleNew() {
    reset(unitSystem)
    clearHash()
    setErrorMsg(null)
    setConflict(null)
    setShareTooLongFlag(false)
    if (toastTimerRef.current !== null) {
      clearTimeout(toastTimerRef.current)
      toastTimerRef.current = null
    }
    setToast(null)
  }

  async function handleOpenProject(id: string) {
    await runAction("Couldn't open project.", async () => {
      const p = await getProject(id)
      dispatchProjectLoad(p)
      closeDialog()
    })
  }

  async function handleSave() {
    setErrorMsg(null)
    setConflict(null)
    try {
      if (!project) {
        const created = await createProject({ name: projectName, unit_system: unitSystem, inputs, selected_solution_key: selectedKey, vehicle_load: vehicleLoad })
        loadProject({ id: created.id, name: created.name, version: created.version, inputs: created.inputs as typeof inputs, selected_solution_key: created.selected_solution_key }, created.vehicle_load)
      } else {
        const updated = await updateProject(project.id, {
          name: projectName,
          unit_system: unitSystem,
          inputs,
          selected_solution_key: selectedKey, vehicle_load: vehicleLoad,
          version: project.version,
        })
        loadProject({ id: updated.id, name: updated.name, version: updated.version, inputs: updated.inputs as typeof inputs, selected_solution_key: updated.selected_solution_key }, updated.vehicle_load)
      }
      showToast('Saved')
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
    await runAction("Couldn't reload project.", async () => {
      const p = await getProject(project.id)
      dispatchProjectLoad(p)
      setConflict(null)
    })
  }

  async function handleSaveAsCopy() {
    await runAction("Couldn't save a copy.", async () => {
      const created = await createProject({ name: `${projectName} (copy)`, unit_system: unitSystem, inputs, selected_solution_key: selectedKey, vehicle_load: vehicleLoad })
      loadProject({ id: created.id, name: created.name, version: created.version, inputs: created.inputs as typeof inputs, selected_solution_key: created.selected_solution_key }, created.vehicle_load)
      setConflict(null)
    })
  }

  async function handleShare() {
    const payload = buildSharePayload({ inputs, selectedKey, view, palletSolutionKey, vehicleLoad } as CaseStoreState, unitSystem)
    const hash = encodeShare(payload)
    if (shareTooLong(hash)) {
      setShareTooLongFlag(true)
      return
    }
    setShareTooLongFlag(false)
    await navigator.clipboard.writeText(window.location.origin + window.location.pathname + hash)
    showToast('Link copied')
  }

  async function handlePdf() {
    if (!selectedKey) return
    setErrorMsg(null)
    try {
      const blob = await caseReportPdf({ inputs, candidate_key: selectedKey, pallet_solution_key: palletSolutionKey ?? undefined, unit_system: unitSystem, vehicle_load: vehicleLoad })
      const url = URL.createObjectURL(blob)
      triggerDownload(url, 'case-report.pdf')
      URL.revokeObjectURL(url)
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'PDF export failed')
    }
  }

  return (
    <div className="top-bar case-actions">
      <div className="top-bar-row">
        <input aria-label="Project name" value={projectName} onChange={(e) => setProjectName(e.target.value)} />
        <button type="button" onClick={handleNew}>
          New
        </button>
        <button type="button" ref={openButtonRef} onClick={() => setDialogOpen(true)}>
          Open
        </button>
        <button type="button" onClick={handleSave} disabled={!isCurrent}>
          Save
        </button>
        <button type="button" ref={myCasesButtonRef} onClick={() => setMyCasesOpen(true)}>
          My cases
        </button>
        <button type="button" onClick={handleShare} disabled={shareOrPdfDisabled}>
          Share link
        </button>
        <button type="button" onClick={handlePdf} disabled={shareOrPdfDisabled}>
          PDF
        </button>
        <button type="button" onClick={() => useShippingStore.getState().setCarriersOpen(true)}>
          Carriers
        </button>
        <UnitToggle />
      </div>

      {toast && (
        <p role="status" className="top-bar-toast">
          {toast}
        </p>
      )}
      {errorMsg && <p role="alert">{errorMsg}</p>}
      {shareTooLongFlag && (
        <div role="alert" className="top-bar-share-too-long">
          <p>Link too long; save the project instead</p>
          <button type="button" onClick={handleSave} disabled={!isCurrent}>
            Save
          </button>
        </div>
      )}
      {conflict && (
        <div role="alert" className="top-bar-conflict">
          <p>
            {conflict.currentVersion !== undefined
              ? `This project was changed elsewhere (now version ${conflict.currentVersion}).`
              : 'This project was changed in another tab.'}
          </p>
          <button type="button" onClick={handleReloadConflict}>
            Reload
          </button>
          <button type="button" onClick={handleSaveAsCopy} disabled={!isCurrent}>
            Save as copy
          </button>
        </div>
      )}

      {dialogOpen && <ProjectsDialog onClose={closeDialog} onOpenProject={handleOpenProject} />}
      {myCasesOpen && <MyCasesDialog onClose={closeMyCases} />}
    </div>
  )
}
