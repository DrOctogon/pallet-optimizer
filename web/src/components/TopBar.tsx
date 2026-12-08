import { useEffect, useRef, useState } from 'react'
import { ApiError, createProject, downloadReport, getProject, updateProject } from '../lib/api.ts'
import { encodeShare, shareTooLong } from '../lib/share.ts'
import type { SharePayloadV4 } from '../lib/share.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'
import type { PalletLike } from '../lib/defaults.ts'
import { useAppStore } from '../state/store.ts'
import type { AppState } from '../state/store.ts'
import { useMixedStore } from '../state/mixedStore.ts'
import { useShippingStore } from '../state/shippingStore.ts'
import type { SolveResult, UnitSystem } from '../lib/schema.ts'
import { postMixedReport } from '../lib/mixedApi.ts'
import { captureCanvasPng } from './Viewer3D.tsx'
import { ProjectsDialog } from './ProjectsDialog.tsx'
import { CaseActions } from './case/CaseActions.tsx'
import { dispatchProjectLoad } from '../lib/projectDispatch.ts'
import { UnitToggle } from './UnitToggle.tsx'
import { triggerDownload } from '../lib/download.ts'

/** New-project pallet default (rule a): GMA for imperial, EUR-1 for metric, from FALLBACK_PALLETS. */
export function defaultPalletForUnit(u: UnitSystem): PalletLike {
  return u === 'imperial' ? FALLBACK_PALLETS[0]! : FALLBACK_PALLETS[1]!
}

/** Clears the `#s=…` share hash without a `hashchange` event (replaceState doesn't fire one). */
export function clearHash() {
  window.history.replaceState(null, '', window.location.pathname + window.location.search)
}

type ConflictState = { currentVersion: number | undefined }

type ShareDecodeError = { message: string; seq: number }

type TopBarProps = {
  result: SolveResult | undefined
  isCurrent?: boolean
  /** R35/W-I2: "there is at least one build in the current result" (mixed mode only), the
   * same gate shape as the Pallet branch's own `hasSelection`. Unused by the pallet/case
   * branches — `MixedAppBody` is the only caller that passes it. */
  hasBuild?: boolean
  shareDecodeError?: ShareDecodeError | null
  onDismissShareError?: () => void
}

/**
 * Top bar (§6, §8): dispatches on `mode` (task W7, controller addition) — in Case mode it
 * renders `CaseActions` instead of the pallet-specific action row below (New/Open/Save/
 * Share/PDF/PNG), leaving Pallet mode byte-for-byte unchanged. A thin wrapper, not an early
 * return inside `PalletTopBar`, so each branch's hooks stay unconditional (rules of hooks).
 */
export function TopBar(props: TopBarProps) {
  const mode = useAppStore((s) => s.mode)
  // Fix round 1, Critical #1: `CaseActions` must receive the real `isCurrent` the app
  // computed (via `useCaseDesign()`), not its own `isCurrent = true` default — otherwise
  // Share/PDF's `!isCurrent` gate never fires through this, the only render path that
  // exists in the running app. `result`/`shareDecodeError`/`onDismissShareError` are
  // pallet-only props `CaseActions` doesn't take, so only `isCurrent` is forwarded.
  if (mode === 'case') return <CaseActions isCurrent={props.isCurrent} />
  // Task W6, §8: the mixed-pallet tool's own top-bar actions, same `isCurrent`-forwarding
  // rule as the Case Designer branch above (never default to `true` for the real app).
  if (mode === 'mixed') return <MixedActions isCurrent={props.isCurrent} hasBuild={props.hasBuild} />
  return <PalletTopBar {...props} />
}

/**
 * Pallet-mode top bar (§6, §8): project name, New/Open/Save with optimistic concurrency,
 * Share link, PDF/PNG export and the unit toggle. `result` is the latest solve result (for
 * the share payload's `solver_version` and to gate Share/PDF/PNG on a real selection).
 * `shareDecodeError` is owned by App (not mirrored into local state): App sets a new
 * `{message, seq}` value on every failed decode — never the same value twice — so React
 * never bails out of a same-value setState and a repeat malformed link always re-renders
 * the banner. New/Duplicate call `onDismissShareError` to tell App to clear it.
 */
function PalletTopBar({
  result,
  isCurrent = true,
  shareDecodeError,
  onDismissShareError,
}: TopBarProps) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const inputs = useAppStore((s) => s.inputs)
  const project = useAppStore((s) => s.project)
  const projectName = useAppStore((s) => s.projectName)
  const setProjectName = useAppStore((s) => s.setProjectName)
  const selectedKey = useAppStore((s) => s.selectedKey)
  const vehicleLoad = useAppStore(s => s.vehicleLoad)
  const palletView = useAppStore(s => s.palletView)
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
  const openButtonRef = useRef<HTMLButtonElement>(null)
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  /** Transient (role="status") toasts — 'Link copied', 'Saved' — auto-dismiss after
   * 4s so they don't sit indefinitely next to unrelated later errors (finding D3).
   * `role="alert"` error banners are untouched: they stay until the user dismisses
   * them or a new action replaces them. Clears any running timer first so a second
   * toast within the window restarts the clock instead of stacking timers. */
  function showToast(message: string) {
    if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current)
    setToast(message)
    toastTimerRef.current = setTimeout(() => {
      setToast(null)
      toastTimerRef.current = null
    }, 4000)
  }

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current)
    }
  }, [])

  // Evaluated once per shared session, after the first *current* solve result arrives
  // (rule e): solver-version drift and a `sel` that doesn't match any current solution.
  // Gated on `isCurrent` (§review Critical #1) — `keepPreviousData` can show a stale
  // result (from before `shared` was set) for the full 300ms debounce window; evaluating
  // against that stale result could emit a false notice and, because the evaluated
  // session is recorded unconditionally, never re-evaluate once the real result lands.
  useEffect(() => {
    if (!result || !shared || !isCurrent) return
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
  }, [result, shared, select, isCurrent])

  const hasSelection = selectedKey !== null

  /** Closes the Open-project dialog and restores focus to the Open button that
   * triggered it — Escape, the × button and a successful project pick all route
   * through this so focus never falls back to <body>. */
  function closeDialog() {
    setDialogOpen(false)
    openButtonRef.current?.focus()
  }

  /** Runs an async top-bar action, clearing any stale error first and, on rejection,
   * surfacing the same role="alert" banner Save/PDF use, naming the action and
   * including the underlying error's message (ApiError's status-derived text, or a
   * plain Error's message) instead of letting the rejection vanish silently. */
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
    newProject(unitSystem, defaultPalletForUnit(unitSystem))
    clearHash()
    setSharedNotices([])
    setErrorMsg(null)
    setConflict(null)
    if (toastTimerRef.current !== null) {
      clearTimeout(toastTimerRef.current)
      toastTimerRef.current = null
    }
    setToast(null)
    onDismissShareError?.()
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
        loadProject(created)
      } else {
        const updated = await updateProject(project.id, {
          name: projectName,
          unit_system: unitSystem,
          inputs,
          selected_solution_key: selectedKey, vehicle_load: vehicleLoad,
          version: project.version,
        })
        loadProject(updated)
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
      loadProject(p)
      setConflict(null)
    })
  }

  async function handleSaveAsCopy() {
    await runAction("Couldn't save a copy.", async () => {
      const created = await createProject({
        name: `${projectName} (copy)`,
        unit_system: unitSystem,
        inputs,
        selected_solution_key: selectedKey, vehicle_load: vehicleLoad,
      })
      loadProject(created)
      setConflict(null)
    })
  }

  async function handleShare() {
    if (!result) return
    const hash = encodeShare({
      schema_version: 1,
      solver_version: result.solver_version,
      unit_system: unitSystem,
      inputs,
      sel: selectedKey,
      vehicle_load: vehicleLoad,
      view: palletView,
    })
    await navigator.clipboard.writeText(window.location.origin + window.location.pathname + hash)
    showToast('Link copied')
  }

  async function handleDuplicate() {
    await runAction("Couldn't duplicate the shared view.", async () => {
      const created = await createProject({
        name: 'Copy of shared view',
        unit_system: unitSystem,
        inputs,
        selected_solution_key: selectedKey, vehicle_load: vehicleLoad,
      })
      exitShared()
      clearHash()
      loadProject(created)
      setSharedNotices([])
      onDismissShareError?.()
    })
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
        vehicle_load: vehicleLoad,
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
        <button type="button" ref={openButtonRef} onClick={() => setDialogOpen(true)}>
          Open
        </button>
        <button type="button" onClick={handleSave} disabled={readOnly || !isCurrent}>
          Save
        </button>
        <button type="button" onClick={handleShare} disabled={!hasSelection || !isCurrent}>
          Share link
        </button>
        <button type="button" onClick={handlePdf} disabled={!hasSelection || !isCurrent}>
          PDF
        </button>
        <button type="button" onClick={handlePng} disabled={!hasSelection || !isCurrent}>
          PNG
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
      {shareDecodeError && <p role="alert">{shareDecodeError.message}</p>}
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
      {shared && (
        <div role="status" className="top-bar-shared">
          <p>Shared view — Duplicate to edit</p>
          <button type="button" onClick={handleDuplicate} disabled={vehicleLoad !== null && !isCurrent}>
            Duplicate
          </button>
        </div>
      )}
      {sharedNotices.map((n) => (
        <p key={n} role="status" className="top-bar-info">
          {n}
        </p>
      ))}

      {dialogOpen && <ProjectsDialog onClose={closeDialog} onOpenProject={handleOpenProject} />}
    </div>
  )
}

/**
 * Mixed-pallet top-bar actions (task W6, spec §7/§8): New/Open/Save (v4 project), Share
 * (v4 payload with the 8,000-char guard and the existing fallback copy), PDF of the whole
 * order and PNG — all gated by `isCurrent`, the same rule slice 1 and Case Designer apply
 * (never defaulted to `true`: `TopBar`'s dispatcher forwards the real value, Fix round 1,
 * Critical #1 precedent). Per-build PDF is a `BuildTable` row action inside `MixedTool.tsx`,
 * not here — this bar's PDF button exports the whole order (§9 "PDF (whole order) and
 * per-build PDF"). PNG reuses `captureCanvasPng()` unchanged: `MixedViewer3D` mounts its own
 * canvas at the same `#viewer3d` id slice 1 uses, and only one tool's viewer is ever mounted
 * at a time (seams §3.4, A-I6).
 */
function MixedActions({ isCurrent = true, hasBuild = true }: { isCurrent?: boolean; hasBuild?: boolean } = {}) {
  const unitSystem = useAppStore((s) => s.unitSystem)
  const toInputs = useMixedStore((s) => s.toInputs)
  const selectedBuildId = useMixedStore((s) => s.selectedBuildId)
  const visibleLayers = useMixedStore((s) => s.visibleLayers)
  const project = useMixedStore((s) => s.project)
  const projectName = useMixedStore((s) => s.projectName)
  const setProjectName = useMixedStore((s) => s.setProjectName)
  const readOnly = useMixedStore((s) => s.readOnly)
  const shared = useMixedStore((s) => s.shared)
  const loadProject = useMixedStore((s) => s.loadProject)
  const reset = useMixedStore((s) => s.reset)
  const exitShared = useMixedStore((s) => s.exitShared)

  const [toast, setToast] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [conflict, setConflict] = useState<ConflictState | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [shareTooLongFlag, setShareTooLongFlag] = useState(false)

  const openButtonRef = useRef<HTMLButtonElement>(null)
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

  function closeDialog() {
    setDialogOpen(false)
    openButtonRef.current?.focus()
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
    const inputs = toInputs()
    if ('errors' in inputs) return // button is isCurrent-gated; this is a defensive no-op
    setErrorMsg(null)
    setConflict(null)
    try {
      if (!project) {
        const created = await createProject({ name: projectName, unit_system: unitSystem, inputs, selected_solution_key: selectedBuildId })
        loadProject({ id: created.id, name: created.name, version: created.version, inputs: created.inputs as typeof inputs, selected_solution_key: created.selected_solution_key }, unitSystem)
      } else {
        const updated = await updateProject(project.id, {
          name: projectName,
          unit_system: unitSystem,
          inputs,
          selected_solution_key: selectedBuildId,
          version: project.version,
        })
        loadProject({ id: updated.id, name: updated.name, version: updated.version, inputs: updated.inputs as typeof inputs, selected_solution_key: updated.selected_solution_key }, unitSystem)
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
    const inputs = toInputs()
    if ('errors' in inputs) return
    await runAction("Couldn't save a copy.", async () => {
      const created = await createProject({ name: `${projectName} (copy)`, unit_system: unitSystem, inputs, selected_solution_key: selectedBuildId })
      loadProject({ id: created.id, name: created.name, version: created.version, inputs: created.inputs as typeof inputs, selected_solution_key: created.selected_solution_key }, unitSystem)
      setConflict(null)
    })
  }

  async function handleShare() {
    const inputs = toInputs()
    if ('errors' in inputs) return
    const payload: SharePayloadV4 = {
      schema_version: 4,
      unit_system: unitSystem,
      inputs,
      view: { selected_build: selectedBuildId, visible_layers: visibleLayers },
    }
    const hash = encodeShare(payload)
    if (shareTooLong(hash)) {
      setShareTooLongFlag(true)
      return
    }
    setShareTooLongFlag(false)
    await navigator.clipboard.writeText(window.location.origin + window.location.pathname + hash)
    showToast('Link copied')
  }

  async function handleDuplicate() {
    const inputs = toInputs()
    if ('errors' in inputs) return
    await runAction("Couldn't duplicate the shared view.", async () => {
      const created = await createProject({ name: 'Copy of shared mixed order', unit_system: unitSystem, inputs, selected_solution_key: selectedBuildId })
      exitShared()
      clearHash()
      loadProject({ id: created.id, name: created.name, version: created.version, inputs: created.inputs as typeof inputs, selected_solution_key: created.selected_solution_key }, unitSystem)
    })
  }

  async function handlePdf() {
    const inputs = toInputs()
    if ('errors' in inputs) return
    setErrorMsg(null)
    try {
      const blob = await postMixedReport(inputs, unitSystem, null)
      const url = URL.createObjectURL(blob)
      triggerDownload(url, 'mixed-pallet-report.pdf')
      URL.revokeObjectURL(url)
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'PDF export failed')
    }
  }

  function handlePng() {
    const dataUrl = captureCanvasPng()
    if (!dataUrl) return
    triggerDownload(dataUrl, 'mixed-pallet.png')
  }

  return (
    <div className="top-bar mixed-actions">
      <div className="top-bar-row">
        <input aria-label="Project name" value={projectName} disabled={readOnly} onChange={(e) => setProjectName(e.target.value)} />
        <button type="button" onClick={handleNew}>
          New
        </button>
        <button type="button" ref={openButtonRef} onClick={() => setDialogOpen(true)}>
          Open
        </button>
        <button type="button" onClick={handleSave} disabled={readOnly || !isCurrent}>
          Save
        </button>
        <button type="button" onClick={handleShare} disabled={!hasBuild || !isCurrent}>
          Share link
        </button>
        <button type="button" onClick={handlePdf} disabled={!hasBuild || !isCurrent}>
          PDF
        </button>
        <button type="button" onClick={handlePng} disabled={!hasBuild || !isCurrent}>
          PNG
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
          <button type="button" onClick={handleSave} disabled={readOnly || !isCurrent}>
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
      {shared && (
        <div role="status" className="top-bar-shared">
          <p>Shared view — Duplicate to edit</p>
          <button type="button" onClick={handleDuplicate} disabled={!isCurrent}>
            Duplicate
          </button>
        </div>
      )}

      {dialogOpen && <ProjectsDialog onClose={closeDialog} onOpenProject={handleOpenProject} />}
    </div>
  )
}
