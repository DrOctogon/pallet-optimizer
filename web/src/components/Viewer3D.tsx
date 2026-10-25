import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { OrbitControls, OrthographicCamera, PerspectiveCamera, Stats } from '@react-three/drei'
import * as THREE from 'three'
import type { InstancedMesh } from 'three'
import type { Inputs, Solution } from '../lib/schema.ts'
import { isOverhanging, toInstances, viewBounds, type ViewBounds } from '../three/instances.ts'
import { useEdgeGeometry } from '../three/edges.ts'
import { CAMERA_FILL_FRACTION, CAMERA_FOV_DEG } from '../three/cameraFit.ts'
import { useAppStore } from '../state/store.ts'
import { useSolve } from '../lib/useSolve.ts'
import { VehicleViewer3D } from './vehicle/VehicleViewer3D.tsx'
import { useFittedCameraPosition } from '../three/useFittedCameraPosition.ts'

type ViewMode = '3D' | 'Top' | 'Front' | 'Side'
const VIEW_MODES: ViewMode[] = ['3D', 'Top', 'Front', 'Side']

const CARDBOARD_COLOR = new THREE.Color('#c8a876')
const OVERHANG_COLOR = new THREE.Color('#e0923a')
// Dark neutral, clearly distinct from the cardboard (#c8a876) and overhang (#e0923a) case
// colours under the scene lights — picked over the old #5a4a30 (too close to cardboard,
// read as noise/solid block at thousands of cases; finding V1).
const EDGE_COLOR = new THREE.Color('#2a2420')
const EDGE_OPACITY = 0.9

/** The oblique viewing direction `CameraRig`'s fitted "On pallet" path has always used
 * (legacy multiplier `[1.4, 1.2, 1.8]`, V1 fix round 1); hoisted to a stable module
 * constant so `useFittedCameraPosition`'s dependency array sees a stable identity. */
const OBLIQUE_DIRECTION: [number, number, number] = [1.4, 1.2, 1.8]

/** `?debug=1` mounts the drei `<Stats />` FPS overlay (§8). */
function isDebugMode(): boolean {
  return new URLSearchParams(window.location.search).get('debug') === '1'
}

/** WebGL availability check (§8): tries `webgl2` then `webgl` on a throwaway canvas. */
export function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return !!(canvas.getContext('webgl2') ?? canvas.getContext('webgl'))
  } catch {
    return false
  }
}

/** Finds the canvas inside `#viewer3d` and returns its PNG data URL, or `null` if absent. */
export function captureCanvasPng(): string | null {
  const canvas = document.querySelector<HTMLCanvasElement>('#viewer3d canvas')
  if (!canvas) return null
  return canvas.toDataURL('image/png')
}

type LayerMeshProps = {
  matrices: Float32Array
  overhangFlags: boolean[]
}

/**
 * One `InstancedMesh` of cases plus a single merged `LineSegments` drawing only the true
 * 12 box edges per case (no face diagonals — `useEdgeGeometry`/`buildEdgePositions` in
 * `../three/edges.ts`, built from the SAME already layer-filtered `matrices` the case
 * mesh uses, so the layer slider hides edges of hidden layers for free). The case
 * material uses `polygonOffset` so the dark edge lines don't z-fight with the case faces
 * at the same depth.
 */
function LayerMesh({ matrices, overhangFlags }: LayerMeshProps) {
  const count = matrices.length / 16
  const meshRef = useRef<InstancedMesh>(null)
  const edgeGeometry = useEdgeGeometry(matrices)

  useLayoutEffect(() => {
    const mesh = meshRef.current
    if (!mesh || count === 0) return

    mesh.instanceMatrix.array.set(matrices)
    mesh.instanceMatrix.needsUpdate = true

    for (let i = 0; i < count; i++) {
      mesh.setColorAt(i, overhangFlags[i] ? OVERHANG_COLOR : CARDBOARD_COLOR)
    }
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }, [matrices, overhangFlags, count])

  if (count === 0) return null

  return (
    <group>
      <instancedMesh key={count} ref={meshRef} args={[undefined, undefined, count]}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial polygonOffset polygonOffsetFactor={1} polygonOffsetUnits={1} />
      </instancedMesh>
      <lineSegments geometry={edgeGeometry}>
        <lineBasicMaterial color={EDGE_COLOR} transparent opacity={EDGE_OPACITY} />
      </lineSegments>
    </group>
  )
}

/**
 * Perspective + OrbitControls for '3D'; a bounds-fitted orthographic camera for the
 * presets. `bounds` is the union of the pallet and load footprints (`viewBounds`,
 * instances.ts) so overhanging — including negative-coordinate — cases aren't cropped
 * out of Top/Front/Side; the camera is centred on the bounds' own centroid (not the
 * pallet's) so asymmetric overhang still frames correctly.
 */
function CameraRig({ view, bounds, fitContent }: { view: ViewMode; bounds: ViewBounds; fitContent?: boolean }) {
  const { size } = useThree()
  const camRef = useRef<THREE.OrthographicCamera | null>(null)
  const fittedCamRef = useRef<THREE.PerspectiveCamera | null>(null)
  const lengthSpan = bounds.maxX - bounds.minX
  const widthSpan = bounds.maxZ - bounds.minZ
  const maxDim = Math.max(lengthSpan, widthSpan, bounds.height) || 1
  const target: [number, number, number] = useMemo(
    () => [(bounds.minX + bounds.maxX) / 2, bounds.height / 2, (bounds.minZ + bounds.maxZ) / 2],
    [bounds.minX, bounds.maxX, bounds.minZ, bounds.maxZ, bounds.height],
  )
  // Always called (rules of hooks): only the fitted "On pallet" path (`fitContent`, view
  // '3D') ever attaches `fittedCamRef` to a mounted camera, so this is a no-op otherwise.
  // `useThree().size` makes the fit re-run on canvas resize (V1 fix round 2, controller
  // finding 1); it never fights `OrbitControls` because it only re-applies on a real
  // target/spans/aspect change, not on every unrelated re-render.
  const fittedInitialPosition = useFittedCameraPosition(fittedCamRef, target, OBLIQUE_DIRECTION, [lengthSpan || 1, bounds.height || 1, widthSpan || 1], CAMERA_FOV_DEG, CAMERA_FILL_FRACTION)

  useLayoutEffect(() => {
    camRef.current?.lookAt(target[0], target[1], target[2])
  }, [view, target])

  if (view === '3D') {
    // `fitContent` opts into the fitted distance (`cameraFit.ts`, V1 fix round 1 finding
    // 1; round 2 made the fit perspective- and aspect-correct); the default (unset — every
    // caller except Case Designer's "On pallet" view, task W6) keeps the original fixed
    // `maxDim`-multiplier position byte-for-byte, so slice 1's own Pallet mode (`App.tsx`'s
    // direct `<Viewer3D>` usage) is unaffected.
    if (fitContent) {
      return (
        <>
          <PerspectiveCamera makeDefault ref={fittedCamRef} fov={CAMERA_FOV_DEG} position={fittedInitialPosition} />
          <OrbitControls target={target} makeDefault />
        </>
      )
    }
    const legacyPosition: [number, number, number] = [
      target[0] + maxDim * 1.4,
      target[1] + maxDim * 1.2,
      target[2] + maxDim * 1.8,
    ]
    return (
      <>
        <PerspectiveCamera makeDefault fov={CAMERA_FOV_DEG} position={legacyPosition} />
        <OrbitControls target={target} makeDefault />
      </>
    )
  }

  const spanByView: Record<'Top' | 'Front' | 'Side', number> = {
    Top: Math.max(lengthSpan, widthSpan),
    Front: Math.max(lengthSpan, bounds.height),
    Side: Math.max(widthSpan, bounds.height),
  }
  const positionByView: Record<'Top' | 'Front' | 'Side', [number, number, number]> = {
    Top: [target[0], target[1] + maxDim * 3, target[2]],
    Front: [target[0], target[1], target[2] + maxDim * 3],
    Side: [target[0] + maxDim * 3, target[1], target[2]],
  }
  const span = spanByView[view]
  const zoom = span > 0 ? (Math.min(size.width, size.height) / (span * 1.2)) : 1

  return (
    <OrthographicCamera makeDefault ref={camRef} position={positionByView[view]} zoom={zoom} near={0.01} far={maxDim * 10} />
  )
}

/**
 * Instanced 3D pallet viewer (§8): one `<Canvas>` with `preserveDrawingBuffer: true` for
 * PNG capture, an `InstancedMesh` per layer type, view presets (3D/Top/Front/Side), a
 * layer slider and an overhang tint. Renders an empty-state message when no solution is
 * selected, and a WebGL-unavailable message when the browser can't do WebGL — both paths
 * keep `<Canvas>` (and thus jsdom's missing WebGL) out of the render tree.
 */
export function Viewer3D({ solution, inputs, fitContent, isCurrent = true }: { solution: Solution | undefined; inputs: Inputs; fitContent?: boolean; isCurrent?: boolean }) {
  const palletView = useAppStore(s => s.palletView)
  const setPalletView = useAppStore(s => s.setPalletView)
  const settings = useAppStore(s => s.vehicleLoad)
  const setSettings = useAppStore(s => s.setVehicleLoad)
  const unitSystem = useAppStore(s => s.unitSystem)
  // Case Designer already owns its three-way toggle; never nest the pallet tool's one.
  if (fitContent) return <PalletViewer3D solution={solution} inputs={inputs} fitContent />
  return <div>
    <div className="viewer3d-toolbar" role="group" aria-label="Pallet view">
      <button type="button" aria-pressed={palletView === 'pallet'} onClick={() => setPalletView('pallet')}>On pallet</button>
      <button type="button" aria-pressed={palletView === 'vehicle'} onClick={() => setPalletView('vehicle')}>On vehicle</button>
    </div>
    {palletView === 'vehicle' ? <PalletVehicleView solution={solution} inputs={inputs} settings={settings} onSettingsChange={setSettings} unitSystem={unitSystem} isCurrent={isCurrent} /> : <PalletViewer3D solution={solution} inputs={inputs} />}
  </div>
}

function PalletVehicleView(props: React.ComponentProps<typeof VehicleViewer3D>) {
  // Reuse the shared solve observer (same cached query as App) rather than trusting a
  // placeholder solution paired with freshly edited inputs. App's legacy caller need
  // not change, and the Case Designer's independent pallet query is unaffected.
  const solve = useSolve()
  return <VehicleViewer3D {...props} isCurrent={props.isCurrent !== false && solve.isCurrent} />
}

function PalletViewer3D({ solution, inputs, fitContent }: { solution: Solution | undefined; inputs: Inputs; fitContent?: boolean }) {
  const [view, setView] = useState<ViewMode>('3D')
  const [visibleLayers, setVisibleLayers] = useState<number>(solution?.layers ?? 1)

  useEffect(() => {
    if (solution) setVisibleLayers(solution.layers)
  }, [solution?.solution_key, solution?.layers])

  if (!solution) {
    return <p className="viewer3d-empty">Select a solution to see it in 3D.</p>
  }

  if (!hasWebGL()) {
    return <p className="viewer3d-empty">3D view needs WebGL, which isn't available in this browser.</p>
  }

  return (
    <Viewer3DCanvas
      solution={solution}
      inputs={inputs}
      view={view}
      setView={setView}
      visibleLayers={visibleLayers}
      setVisibleLayers={setVisibleLayers}
      fitContent={fitContent}
    />
  )
}

type Viewer3DCanvasProps = {
  solution: Solution
  inputs: Inputs
  view: ViewMode
  setView: (v: ViewMode) => void
  visibleLayers: number
  setVisibleLayers: (n: number) => void
  fitContent?: boolean
}

function Viewer3DCanvas({ solution, inputs, view, setView, visibleLayers, setVisibleLayers, fitContent }: Viewer3DCanvasProps) {
  const pallet = inputs.pallet
  const caseHeightMm = inputs.case.height_mm
  // Stats overlay anchors inside the viewer frame (via `parent`), not the page
  // body, so `?debug=1` never covers the app title (finding V2).
  const canvasWrapRef = useRef<HTMLDivElement>(null)

  const { a, b } = useMemo(
    () => toInstances(solution, pallet, caseHeightMm, visibleLayers),
    [solution, pallet, caseHeightMm, visibleLayers],
  )

  const aOverhang = useMemo(() => solution.layer_a.map((p) => isOverhanging(p, pallet)), [solution.layer_a, pallet])
  const bOverhang = useMemo(() => (solution.layer_b ?? []).map((p) => isOverhanging(p, pallet)), [solution.layer_b, pallet])

  const aLayerCount = a.length / 16 / Math.max(solution.layer_a.length, 1)
  const bLayerCount = solution.layer_b && solution.layer_b.length > 0 ? b.length / 16 / solution.layer_b.length : 0
  const aFlags = useMemo(
    () => Array.from({ length: Math.max(aLayerCount, 0) }, () => aOverhang).flat(),
    [aOverhang, aLayerCount],
  )
  const bFlags = useMemo(
    () => Array.from({ length: Math.max(bLayerCount, 0) }, () => bOverhang).flat(),
    [bOverhang, bLayerCount],
  )

  const totalInstances = a.length / 16 + b.length / 16

  const lengthM = pallet.length_mm / 1000
  const widthM = pallet.width_mm / 1000
  const heightM = solution.load_height_mm / 1000
  const bounds = useMemo(() => viewBounds(solution, pallet), [solution, pallet])

  const debug = isDebugMode()

  return (
    <div className="viewer3d-wrap">
      <div className="viewer3d-toolbar" role="group" aria-label="View">
        {VIEW_MODES.map((v) => (
          <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>
            {v}
          </button>
        ))}
      </div>
      <label className="viewer3d-layer-slider">
        Visible layers
        <input
          type="range"
          min={1}
          max={solution.layers}
          value={visibleLayers}
          aria-label="Visible layers"
          onChange={(e) => setVisibleLayers(Number(e.target.value))}
        />
        <span>
          {visibleLayers} / {solution.layers}
        </span>
      </label>
      <div id="viewer3d" data-instances={totalInstances} className="viewer3d-canvas-wrap" ref={canvasWrapRef}>
        <Canvas gl={{ preserveDrawingBuffer: true }}>
          <ambientLight intensity={0.6} />
          <directionalLight position={[lengthM, heightM * 2, widthM]} intensity={0.8} />
          <CameraRig view={view} bounds={bounds} fitContent={fitContent} />
          <mesh position={[0, pallet.height_mm / 2000, 0]}>
            <boxGeometry args={[lengthM, pallet.height_mm / 1000, widthM]} />
            <meshStandardMaterial color="#8a6d3b" />
          </mesh>
          <LayerMesh matrices={a} overhangFlags={aFlags} />
          <LayerMesh matrices={b} overhangFlags={bFlags} />
          {debug && <Stats className="viewer3d-stats" parent={canvasWrapRef as RefObject<HTMLElement>} />}
        </Canvas>
      </div>
    </div>
  )
}
