import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import type { UseVehicleLoadResult } from '../../lib/useVehicleLoad.ts'
import type { InstancedMesh } from 'three'
import { useQuery } from '@tanstack/react-query'
import { Canvas } from '@react-three/fiber'
import { OrbitControls, PerspectiveCamera } from '@react-three/drei'
import * as THREE from 'three'
import { useCaseStore } from '../../state/caseStore.ts'
import type { CandidateV3 } from '../../lib/caseSchemaV3.ts'
import { solveRequest } from '../../lib/api.ts'
import type { Inputs, Solution } from '../../lib/schema.ts'
import { stableKey } from '../../lib/stableKey.ts'
import { Viewer3D, hasWebGL } from '../Viewer3D.tsx'
import { FAMILY_LABELS } from '../SolutionTable.tsx'
import { buildCaseScene, outsideBoxBounds, toInstanceMatrices } from '../../three/caseScene.ts'
import type { CaseScene, CaseSpec, Product } from '../../three/caseScene.ts'
import { useEdgeGeometry } from '../../three/edges.ts'
import { CAMERA_FILL_FRACTION, CAMERA_FOV_DEG } from '../../three/cameraFit.ts'
import { useAppStore } from '../../state/store.ts'
import { VehicleViewer3D } from '../vehicle/VehicleViewer3D.tsx'
import { useFittedCameraPosition } from '../../three/useFittedCameraPosition.ts'

type CaseViewMode = 'case' | 'pallet' | 'vehicle'
const VIEW_LABELS: { mode: CaseViewMode; label: string }[] = [
  { mode: 'case', label: 'In case' },
  { mode: 'pallet', label: 'On pallet' },
  { mode: 'vehicle', label: 'On vehicle' },
]

const PRODUCT_COLOR = new THREE.Color('#4a7fb5')
const WALL_COLOR = new THREE.Color('#c8a876')
const DIVIDER_COLOR = new THREE.Color('#8a6d3b')
const EDGE_COLOR = new THREE.Color('#2a2420')

/** Builds the slice-1 `Inputs` needed to solve a candidate's derived case on the pallet
 * (spec §8: "the slice 1 viewer fed by `/api/solve` for the candidate's `pallet_case`"). The
 * case-design pallet/constraints shapes are structurally identical to slice 1's. */
type CaseViewerCandidate = Pick<CandidateV3, 'candidate_key' | 'pallet_case' | 'arrangement' | 'inside_mm' | 'outside_mm'> & {
  pallet: Pick<CandidateV3['pallet'], 'solution_key'>
} & Partial<Pick<CandidateV3, 'inner' | 'case_arrangement' | 'units_per_case'>>

function buildPalletInputs(candidate: CaseViewerCandidate, pallet: Inputs['pallet'], constraints: Inputs['constraints']): Inputs {
  return {
    schema_version: 1,
    mode: 'single_sku_case',
    case: candidate.pallet_case,
    pallet,
    constraints,
  }
}

type CaseViewer3DProps = {
  candidate: CaseViewerCandidate | undefined
  product: Product
  caseSpec: CaseSpec
  // Whether the design result this candidate came from is still current (not stale while a
  // newer solve is in flight — same convention as `SolutionTable`/`CandidateTable`'s
  // `isCurrent` prop, task W8). Defaults to true so existing callers/tests are unaffected.
  isCurrent?: boolean
  vehicleQuery?: UseVehicleLoadResult
}

/** "17 per layer × 6 layers = 102 cases · Pinwheel · Proven optimal" (task W8, §8/C3). */
function patternSummaryText(s: Solution): string {
  return `${s.cases_per_layer} per layer × ${s.layers} layers = ${s.cases_per_pallet} cases · ${FAMILY_LABELS[s.family]} · ${
    s.proven_optimal ? 'Proven optimal' : 'Not proven'
  }`
}

/** "Pinwheel, 17 × 6 = 102" — one `<option>` label (task W8). */
function patternOptionLabel(s: Solution): string {
  return `${FAMILY_LABELS[s.family]}, ${s.cases_per_layer} × ${s.layers} = ${s.cases_per_pallet}`
}

/**
 * Case Designer centre 3D view (task W6, §8): toggles between "In case" (the candidate's
 * products on their grid, translucent walls at caliper thickness, dividers) and "On pallet"
 * (slice 1's `Viewer3D` fed by `/api/solve` run on the candidate's `pallet_case`, plus a
 * "Pallet pattern" selector and summary line over the full slice-1 solution list, task W8).
 * Writes `view` and `palletSolutionKey` to `caseStore` so the toggle and pallet selection
 * round-trip through a share link (W7).
 */
export function CaseViewer3D({ candidate, product, caseSpec, isCurrent = true, vehicleQuery }: CaseViewer3DProps) {
  const view = useCaseStore((s) => s.view)
  const palletSolutionKey = useCaseStore((s) => s.palletSolutionKey)
  const setView = useCaseStore((s) => s.setView)
  const setPalletSolutionKey = useCaseStore((s) => s.setPalletSolutionKey)
  const pallet = useCaseStore((s) => s.inputs.pallet)
  const constraints = useCaseStore((s) => s.inputs.constraints)
  const vehicleSettings = useCaseStore(s => s.vehicleLoad)
  const setVehicleSettings = useCaseStore(s => s.setVehicleLoad)
  const unitSystem = useAppStore(s => s.unitSystem)

  // The query key must track the actual slice-1 Inputs sent (pallet_case + pallet +
  // constraints), not just `candidate_key` alone: `candidate_key` is derived from case
  // geometry (§5.3) and is unchanged by a pallet/constraints edit, so keying off it alone
  // would silently serve a stale "On pallet" solve after editing the pallet and reselecting
  // the same candidate. Keep `candidate_key` in the key too (a different candidate must
  // always solve fresh, even when its derived `pallet_case` happens to be identical).
  const palletSolveKey = candidate ? stableKey({ pallet_case: candidate.pallet_case, pallet, constraints }) : null
  const palletQuery = useQuery({
    queryKey: ['case-pallet-solve', candidate?.candidate_key, palletSolveKey],
    queryFn: ({ signal }) => solveRequest(buildPalletInputs(candidate!, pallet, constraints), signal),
    enabled: (view === 'pallet' || view === 'vehicle') && candidate !== undefined && isCurrent,
    staleTime: Infinity,
  })

  // `solution_key` ("upright|family|stack_mode", pipeline.py:209) is candidate-independent
  // — a small, shared value space — so "is this key still valid for the new result" alone
  // can't tell a genuine candidate switch apart from a coincidental key collision (W8 review
  // ⚠️). Track the candidate the current `palletSolutionKey` actually belongs to and force a
  // reset to *that candidate's own* default the moment the candidate changes, before falling
  // back to the ordinary validity check below (which still carries a share-restored key
  // through on first mount, per §8 — this ref starts at the initial candidate, so the first
  // render is never treated as a "switch").
  const candidateKey = candidate?.candidate_key
  const ownerCandidateKeyRef = useRef(candidateKey)

  useEffect(() => {
    if (!candidate || !palletQuery.data) return

    const candidateChanged = ownerCandidateKeyRef.current !== candidateKey
    ownerCandidateKeyRef.current = candidateKey

    if (candidateChanged) {
      setPalletSolutionKey(candidate.pallet.solution_key)
      return
    }

    // Default the store's pallet solution key to the candidate's own best-known solution
    // once the solve result is in, unless it's already a valid key for that result (e.g.
    // restored from a share link, W7).
    const stillValid = palletQuery.data.solutions.some((s) => s.solution_key === palletSolutionKey)
    if (!stillValid) setPalletSolutionKey(candidate.pallet.solution_key)
  }, [candidate, candidateKey, palletQuery.data, palletSolutionKey, setPalletSolutionKey])

  const scene = useMemo(() => {
    if (!candidate) return undefined
    return buildCaseScene(candidate, product, caseSpec)
  }, [candidate, product, caseSpec])

  if (!candidate || !scene) {
    return <p className="viewer3d-empty">Select a candidate to see it in 3D.</p>
  }

  const palletInputs = buildPalletInputs(candidate, pallet, constraints)
  const palletSolutions = palletQuery.data?.solutions ?? []
  // Controlled <select> value: the store's key when it's valid for this result, else the
  // first (best-ranked, §5.5) solution — covers both the share-load-restored case and the
  // render before the defaulting effect above has run (task W8).
  const activeSolutionKey: string =
    (palletSolutionKey !== null && palletSolutions.some((s) => s.solution_key === palletSolutionKey) ? palletSolutionKey : palletSolutions[0]?.solution_key) ?? ''
  const palletSolution = palletSolutions.find((s) => s.solution_key === activeSolutionKey)
  const patternSelectDisabled = !isCurrent || palletQuery.isFetching || palletSolutions.length === 0

  return (
    <div className="case-viewer3d-wrap" data-testid="case-viewer3d">
      <div className="viewer3d-toolbar" role="group" aria-label="Case view">
        {VIEW_LABELS.map((v) => (
          <button key={v.mode} type="button" aria-pressed={view === v.mode} onClick={() => setView(v.mode)}>
            {v.label}
          </button>
        ))}
      </div>
      {view === 'case' && <>
        {scene.productsHidden && <p>More than 20,000 products; showing solid inner cartons.</p>}
        <InCaseView scene={scene} />
      </>}
      {(view === 'pallet' || view === 'vehicle') && (
        <div className="pallet-pattern-panel">
          <label htmlFor="pallet-pattern-select">Pallet pattern</label>
          <select
            id="pallet-pattern-select"
            value={activeSolutionKey}
            disabled={patternSelectDisabled}
            onChange={(e) => setPalletSolutionKey(e.target.value)}
          >
            {palletSolutions.map((s) => (
              <option key={s.solution_key} value={s.solution_key}>
                {patternOptionLabel(s)}
              </option>
            ))}
          </select>
          {palletQuery.isError && <p role="alert">Could not load the pallet pattern. Try selecting it again.</p>}
          {view === 'vehicle' ? <VehicleViewer3D
            solution={palletSolution}
            inputs={palletInputs}
            settings={vehicleSettings}
            onSettingsChange={setVehicleSettings}
            unitSystem={unitSystem}
            loadKey={candidate.candidate_key}
            units={(candidate.units_per_case ?? candidate.arrangement.nx * candidate.arrangement.ny * candidate.arrangement.nz) * (palletSolution?.cases_per_pallet ?? 0)}
            unitLabel="units"
            vehicleQuery={vehicleQuery}
            isCurrent={isCurrent && !palletQuery.isFetching && !palletQuery.isError}
          /> : <>
            {palletSolution && <p data-testid="pallet-summary">{patternSummaryText(palletSolution)}</p>}
            <Viewer3D solution={palletSolution} inputs={palletInputs} fitContent />
          </>}
        </div>
      )}
    </div>
  )
}

/** The "In case" canvas: instanced products, translucent walls, divider slabs. Shares the
 * same WebGL-unavailable gate as slice 1's `Viewer3D` (`hasWebGL`, Viewer3D.tsx) so jsdom
 * (no WebGL context) never mounts a real `<Canvas>`. */
function InCaseView({ scene }: { scene: CaseScene }) {
  if (!hasWebGL()) {
    return <p className="viewer3d-empty">3D view needs WebGL, which isn't available in this browser.</p>
  }
  return <CaseCanvas scene={scene} />
}

type BoxMeshesProps = { boxes: CaseScene['walls']; center: { x_mm: number; y_mm: number; z_mm: number }; color: THREE.Color; opacity: number }

/** Plain (non-instanced) boxes — walls and dividers are a handful of slabs each, so one
 * `<mesh>` per box is simpler than instancing and keeps per-box opacity/material trivial. */
function BoxMeshes({ boxes, center, color, opacity }: BoxMeshesProps) {
  return (
    <>
      {boxes.map((b, i) => {
        const position: [number, number, number] = [
          (b.x_mm + b.dx_mm / 2 - center.x_mm) / 1000,
          (b.z_mm + b.dz_mm / 2 - center.z_mm) / 1000,
          (b.y_mm + b.dy_mm / 2 - center.y_mm) / 1000,
        ]
        const scale: [number, number, number] = [b.dx_mm / 1000, b.dz_mm / 1000, b.dy_mm / 1000]
        return (
          <mesh key={i} position={position} scale={scale}>
            <boxGeometry args={[1, 1, 1]} />
            <meshStandardMaterial color={color} transparent={opacity < 1} opacity={opacity} depthWrite={opacity >= 1} />
          </mesh>
        )
      })}
    </>
  )
}

/** Instanced products (opaque) plus their true box-edge outlines (slice 1's `three/edges.ts`,
 * same pattern `Viewer3D.tsx`'s `LayerMesh` uses for pallet cases). */
function ProductMesh({ scene, center }: { scene: CaseScene; center: { x_mm: number; y_mm: number; z_mm: number } }) {
  const matrices = useMemo(() => toInstanceMatrices(scene.products, center), [scene.products, center])
  const edgeGeometry = useEdgeGeometry(matrices)
  const count = scene.products.length
  const meshRef = useRef<InstancedMesh>(null)

  useLayoutEffect(() => {
    const mesh = meshRef.current
    if (!mesh || count === 0) return
    mesh.instanceMatrix.array.set(matrices)
    mesh.instanceMatrix.needsUpdate = true
  }, [matrices, count])

  if (count === 0) return null

  return (
    <group>
      <instancedMesh key={count} ref={meshRef} args={[undefined, undefined, count]}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial color={PRODUCT_COLOR} polygonOffset polygonOffsetFactor={1} polygonOffsetUnits={1} />
      </instancedMesh>
      <lineSegments geometry={edgeGeometry}>
        <lineBasicMaterial color={EDGE_COLOR} transparent opacity={0.9} />
      </lineSegments>
    </group>
  )
}

const CASE_TARGET: [number, number, number] = [0, 0, 0]
const CASE_OBLIQUE_DIRECTION: [number, number, number] = [1.4, 1.2, 1.8]

/** Real-GPU-only canvas: `hasWebGL()` keeps this out of the jsdom test render tree (same
 * gate as slice 1's `Viewer3D`), so it's exercised by manual/browser verification, not unit
 * tests. `preserveDrawingBuffer` matches `Viewer3D.tsx` for PNG capture parity. */
function CaseCanvas({ scene }: { scene: CaseScene }) {
  const bounds = outsideBoxBounds(scene)
  const center = {
    x_mm: (bounds.minX + bounds.maxX) / 2,
    y_mm: (bounds.minY + bounds.maxY) / 2,
    z_mm: (bounds.minZ + bounds.maxZ) / 2,
  }
  const spans: [number, number, number] = [
    (bounds.maxX - bounds.minX) / 1000 || 1,
    (bounds.maxZ - bounds.minZ) / 1000 || 1,
    (bounds.maxY - bounds.minY) / 1000 || 1,
  ]
  const maxDim = Math.max(...spans)

  return (
    <div id="case-viewer3d-canvas" className="viewer3d-canvas-wrap">
      <Canvas gl={{ preserveDrawingBuffer: true }}>
        <ambientLight intensity={0.6} />
        <directionalLight position={[maxDim, maxDim * 2, maxDim]} intensity={0.8} />
        <FittedCaseCamera spans={spans} />
        <ProductMesh scene={scene} center={center} />
        <BoxMeshes boxes={scene.inners} center={center} color={WALL_COLOR} opacity={scene.productsHidden ? 1 : 0.2} />
        <BoxMeshes boxes={scene.walls} center={center} color={WALL_COLOR} opacity={0.25} />
        <BoxMeshes boxes={scene.dividers} center={center} color={DIVIDER_COLOR} opacity={0.85} />
      </Canvas>
    </div>
  )
}

/** Camera + controls for `CaseCanvas`, fitted to `spans` so every corner of the case's
 * outer box projects inside the frustum with margin (`useFittedCameraPosition`,
 * `cameraFit.ts`'s perspective- and aspect-correct corner fit — V1 fix round 2, controller
 * finding 1: round 1's vertical-only, orthographic-style fit clipped the bottom corner). A
 * dedicated child of `<Canvas>` (not computed in `CaseCanvas` itself) because the aspect
 * ratio comes from `useThree().size`, only available inside the canvas's render tree. */
function FittedCaseCamera({ spans }: { spans: [number, number, number] }) {
  const camRef = useRef<THREE.PerspectiveCamera>(null)
  const initialPosition = useFittedCameraPosition(camRef, CASE_TARGET, CASE_OBLIQUE_DIRECTION, spans, CAMERA_FOV_DEG, CAMERA_FILL_FRACTION)
  return (
    <>
      <PerspectiveCamera makeDefault ref={camRef} fov={CAMERA_FOV_DEG} position={initialPosition} />
      <OrbitControls target={CASE_TARGET} makeDefault />
    </>
  )
}
