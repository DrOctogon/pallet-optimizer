import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { OrbitControls, OrthographicCamera, PerspectiveCamera } from '@react-three/drei'
import * as THREE from 'three'
import type { InstancedMesh } from 'three'
import type { MixedSku, PalletBuild } from '../../lib/mixedSchema.ts'
import { buildMixedScene, MIXED_PALETTE, visiblePlacementsBySku, type MixedMesh, type MixedScene, type MixedScenePlacement } from '../../three/mixedScene.ts'
import { CAMERA_FILL_FRACTION, CAMERA_FOV_DEG } from '../../three/cameraFit.ts'
import { useFittedCameraPosition } from '../../three/useFittedCameraPosition.ts'
import { hasWebGL } from '../Viewer3D.tsx'

export type MixedPalletDims = { length_mm: number; width_mm: number; height_mm: number }

/** Content of the hover tooltip (§8: "Hover shows SKU, name, dims and layer"). */
export type MixedHoverInfo = { skuId: string; name: string | null; dx_mm: number; dy_mm: number; dz_mm: number; layerIndex: number }

export type MixedViewer3DProps = {
  /** The selected build (W5/W6 own selection; this component is purely controlled). */
  build: PalletBuild | undefined
  /** The order's SKUs in input order — the same list `MixedLegend` reads, so the two always
   * agree on colour index and display name. */
  skus: MixedSku[]
  pallet: MixedPalletDims
  /** 1-based count of visible layers from the deck up (mirrors `Viewer3D`'s `visibleLayers`). */
  visibleLayers: number
  onVisibleLayersChange: (n: number) => void
  /** Set by the build list (§8: "it sets the layer slider to that layer and shows it from
   * above with the layers above it hidden") — this component only reacts to it by switching
   * its own camera to a top-down orthographic view; it never writes it back. */
  topView: boolean
  /** Set by `MixedLegend`'s selection (or any other caller); dims every other SKU's cases. */
  highlightedSku: string | null
}

const OBLIQUE_DIRECTION: [number, number, number] = [1.4, 1.2, 1.8]
// Grey-out colour for every SKU other than `highlightedSku` — distinct from the deck brown
// (#8a6d3b) and every `MIXED_PALETTE` entry, legible against both.
const DIMMED_COLOR = new THREE.Color('#9a948c')

/**
 * The pure scene's corner-origin, deck-top-relative frame (`mixedScene.ts`) translated into
 * this app's established pallet-centred, deck-topped world frame (same convention
 * `Viewer3D`/`instances.ts` use): X and Z centred on the pallet footprint, Y measured from the
 * deck's own top. Returned as a translation for a wrapping `<group>` plus camera-framing bounds
 * in that same world frame — kept local to this component (not `mixedScene.ts`) since it needs
 * `pallet`, which the pure scene builder deliberately doesn't take (brief: pure, no WebGL).
 *
 * R37b (controller ego-lite finding): the real build filled only ~35% of the canvas height
 * instead of the ~70% `CAMERA_FILL_FRACTION`/`fitCameraPosition` deliver for the Pallet tool
 * (`Viewer3D.tsx`'s `CameraRig`) with the exact same fit function. Root cause: `bounds.height`
 * (from `mixedScene.ts`'s `boundsForBuild`) is already `build.load_height_mm` — ground-to-top,
 * deck included, mirroring `instances.ts`'s `viewBounds().height = solution.load_height_mm`
 * (see R13: "build `load_height_mm` = pallet height + Σ layer heights"). Adding `deckHeight`
 * again here double-counted the deck: the vertical span/target handed to
 * `useFittedCameraPosition` was inflated by a full extra `deckHeight` and shifted upward by
 * half of it, so the fitted camera backed off further than the real geometry needed and
 * looked slightly above its true centre — both shrink the build's apparent fill. Exported for
 * a direct unit test (jsdom has no WebGL, so this pure function is the only testable seam).
 */
export function worldFrame(bounds: MixedScene['bounds'], pallet: MixedPalletDims) {
  const halfL = pallet.length_mm / 2000
  const halfW = pallet.width_mm / 2000
  const deckHeight = pallet.height_mm / 1000
  const groupPosition: [number, number, number] = [-halfL, deckHeight, -halfW]
  const minX = Math.min(0, bounds.minX) - halfL
  const maxX = Math.max(pallet.length_mm / 1000, bounds.maxX) - halfL
  const minZ = Math.min(0, bounds.minZ) - halfW
  const maxZ = Math.max(pallet.width_mm / 1000, bounds.maxZ) - halfW
  const height = bounds.height
  return { groupPosition, minX, maxX, minZ, maxZ, height }
}

/** `/debug=1` is Viewer3D's convention; this component skips the Stats overlay (not asked
 * for in the brief) but keeps the WebGL + empty-state gates identical to it. */
export function MixedViewer3D({ build, skus, pallet, visibleLayers, onVisibleLayersChange, topView, highlightedSku }: MixedViewer3DProps) {
  if (!build) {
    return <p className="viewer3d-empty">Select a build to see it in 3D.</p>
  }
  if (!hasWebGL()) {
    return <p className="viewer3d-empty">3D view needs WebGL, which isn't available in this browser.</p>
  }
  return (
    <MixedViewer3DCanvas
      build={build}
      skus={skus}
      pallet={pallet}
      visibleLayers={visibleLayers}
      onVisibleLayersChange={onVisibleLayersChange}
      topView={topView}
      highlightedSku={highlightedSku}
    />
  )
}

type CanvasProps = Required<Omit<MixedViewer3DProps, 'build'>> & { build: PalletBuild }

function MixedViewer3DCanvas({ build, skus, pallet, visibleLayers, onVisibleLayersChange, topView, highlightedSku }: CanvasProps) {
  const skuOrder = useMemo(() => skus.map((s) => s.sku_id), [skus])
  const nameBySku = useMemo(() => new Map(skus.map((s) => [s.sku_id, s.name])), [skus])
  const scene = useMemo(() => buildMixedScene(build, skuOrder, visibleLayers), [build, skuOrder, visibleLayers])
  const hoverEntries = useMemo(() => visiblePlacementsBySku(build, visibleLayers), [build, visibleLayers])
  const frame = useMemo(() => worldFrame(scene.bounds, pallet), [scene.bounds, pallet])
  const [hover, setHover] = useState<MixedHoverInfo | null>(null)
  const canvasWrapRef = useRef<HTMLDivElement>(null)

  const target: [number, number, number] = useMemo(
    () => [(frame.minX + frame.maxX) / 2, frame.height / 2, (frame.minZ + frame.maxZ) / 2],
    [frame.minX, frame.maxX, frame.height, frame.minZ, frame.maxZ],
  )
  const spans: [number, number, number] = [frame.maxX - frame.minX || 1, frame.height || 1, frame.maxZ - frame.minZ || 1]

  function hoverFor(skuId: string, instanceId: number | undefined): MixedHoverInfo | null {
    if (instanceId === undefined) return null
    const entry = hoverEntries.get(skuId)?.[instanceId]
    if (!entry) return null
    return { skuId, name: nameBySku.get(skuId) ?? null, dx_mm: entry.placement.dx_mm, dy_mm: entry.placement.dy_mm, dz_mm: entry.placement.dz_mm, layerIndex: entry.layerIndex }
  }

  const lengthM = pallet.length_mm / 1000
  const widthM = pallet.width_mm / 1000
  const deckHeightM = pallet.height_mm / 1000

  return (
    <div className="mixed-viewer3d-wrap">
      <label className="viewer3d-layer-slider">
        Visible layers
        <input
          type="range"
          min={1}
          max={Math.max(build.layers.length, 1)}
          value={visibleLayers}
          aria-label="Visible layers"
          onChange={(e) => onVisibleLayersChange(Number(e.target.value))}
        />
        <span>
          {visibleLayers} / {build.layers.length}
        </span>
      </label>
      <p className="mixed-viewer3d-hover" role="status">
        {hover
          ? `${hover.skuId}${hover.name ? ` · ${hover.name}` : ''} · ${hover.dx_mm} × ${hover.dy_mm} × ${hover.dz_mm} mm · Layer ${hover.layerIndex + 1}`
          : 'Hover a case to see its SKU, name, dimensions and layer.'}
      </p>
      <div id="viewer3d" data-instances={scene.meshes.reduce((n, m) => n + m.count, 0)} className="viewer3d-canvas-wrap" ref={canvasWrapRef}>
        <Canvas gl={{ preserveDrawingBuffer: true }}>
          <ambientLight intensity={0.6} />
          <directionalLight position={[lengthM, deckHeightM + spans[1], widthM]} intensity={0.8} />
          <MixedCameraRig target={target} spans={spans} topView={topView} />
          <mesh position={[0, deckHeightM / 2, 0]}>
            <boxGeometry args={[lengthM, deckHeightM, widthM]} />
            <meshStandardMaterial color="#8a6d3b" />
          </mesh>
          <group position={frame.groupPosition}>
            {scene.meshes.map((mesh) => (
              <MixedSkuMesh
                key={mesh.skuId}
                mesh={mesh}
                dimmed={highlightedSku !== null && highlightedSku !== mesh.skuId}
                onHover={(instanceId) => setHover(hoverFor(mesh.skuId, instanceId))}
              />
            ))}
            {scene.edges.length > 0 && <MixedEdges positions={scene.edges} />}
          </group>
        </Canvas>
      </div>
    </div>
  )
}

function MixedCameraRig({ target, spans, topView }: { target: [number, number, number]; spans: [number, number, number]; topView: boolean }) {
  const { size } = useThree()
  const camRef = useRef<THREE.PerspectiveCamera | null>(null)
  const orthoRef = useRef<THREE.OrthographicCamera | null>(null)
  const fittedPosition = useFittedCameraPosition(camRef, target, OBLIQUE_DIRECTION, spans, CAMERA_FOV_DEG, CAMERA_FILL_FRACTION)

  // D1 visual-pass finding: a fresh `<OrthographicCamera>` mounts (a new `orthoRef.current`)
  // every time `topView` flips true — this effect must re-run then too, not just when
  // `target` itself changes, or the newly-mounted camera keeps three.js's default
  // orientation (looking down -Z) instead of pointing at the build, rendering nothing
  // (DOM/pixel-confirmed: every sampled pixel fully transparent in top view before this fix).
  useLayoutEffect(() => {
    orthoRef.current?.lookAt(target[0], target[1], target[2])
  }, [target, topView])

  if (topView) {
    const span = Math.max(spans[0], spans[2]) || 1
    const zoom = Math.min(size.width, size.height) / (span * 1.2)
    return <OrthographicCamera makeDefault ref={orthoRef} position={[target[0], target[1] + Math.max(spans[0], spans[1], spans[2]) * 3, target[2]]} zoom={zoom} near={0.01} far={Math.max(spans[0], spans[1], spans[2]) * 10} />
  }

  return (
    <>
      <PerspectiveCamera makeDefault ref={camRef} fov={CAMERA_FOV_DEG} position={fittedPosition} />
      <OrbitControls target={target} makeDefault />
    </>
  )
}

type MixedSkuMeshProps = { mesh: MixedMesh; dimmed: boolean; onHover: (instanceId: number | undefined) => void }

/** One `InstancedMesh` per SKU (seams §3.5), coloured by `mesh.colorIndex` into
 * `MIXED_PALETTE`, or `DIMMED_COLOR` for every SKU but the highlighted one. Hover (pointer
 * move/out) reports the instance's index up to the parent, which resolves it to the actual
 * placement via `visiblePlacementsBySku` (same grouping `buildMixedScene` used to build these
 * very matrices, so instance `i` always means the same placement in both places). */
function MixedSkuMesh({ mesh, dimmed, onHover }: MixedSkuMeshProps) {
  const ref = useRef<InstancedMesh>(null)
  const { count, colorIndex, matrices } = mesh

  useLayoutEffect(() => {
    const m = ref.current
    if (!m || count === 0) return
    m.instanceMatrix.array.set(matrices)
    m.instanceMatrix.needsUpdate = true
    const color = new THREE.Color(dimmed ? DIMMED_COLOR : (MIXED_PALETTE[colorIndex % MIXED_PALETTE.length] ?? MIXED_PALETTE[0]!))
    for (let i = 0; i < count; i++) m.setColorAt(i, color)
    if (m.instanceColor) m.instanceColor.needsUpdate = true
  }, [matrices, count, colorIndex, dimmed])

  if (count === 0) return null

  return (
    <instancedMesh
      key={`${mesh.skuId}-${count}`}
      ref={ref}
      args={[undefined, undefined, count]}
      onPointerMove={(e) => {
        e.stopPropagation()
        onHover(e.instanceId)
      }}
      onPointerOut={() => onHover(undefined)}
    >
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial polygonOffset polygonOffsetFactor={1} polygonOffsetUnits={1} />
    </instancedMesh>
  )
}

const EDGE_COLOR = new THREE.Color('#2a2420')

/** Merged edge lines for every visible SKU's cases (`buildMixedScene`'s combined `edges`
 * buffer — one `LineSegments`, not one per SKU, mirroring `edges.ts`'s single-mesh-per-layer
 * recommendation at scale). Disposes its geometry on unmount/positions change. */
function MixedEdges({ positions }: { positions: Float32Array }) {
  const geometry = useMemo(() => {
    const geom = new THREE.BufferGeometry()
    geom.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    return geom
  }, [positions])

  useEffect(() => {
    return () => geometry.dispose()
  }, [geometry])

  return (
    <lineSegments geometry={geometry}>
      <lineBasicMaterial color={EDGE_COLOR} transparent opacity={0.9} />
    </lineSegments>
  )
}

// Re-exported so callers (hover lookup consumers, tests) never need to reach into
// `mixedScene.ts` just to describe a placement's identity.
export type { MixedScenePlacement }
