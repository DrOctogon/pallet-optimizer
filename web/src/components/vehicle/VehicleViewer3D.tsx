import { useLayoutEffect, useMemo, useRef } from 'react'
import { Canvas } from '@react-three/fiber'
import { OrbitControls, PerspectiveCamera } from '@react-three/drei'
import { BufferGeometry, EdgesGeometry, BoxGeometry, InstancedMesh, Matrix4, PerspectiveCamera as Camera } from 'three'
import type { Inputs, Solution, UnitSystem } from '../../lib/schema.ts'
import type { Vehicle, VehicleLoadInputs, VehicleSettings } from '../../lib/vehicleSchema.ts'
import { unitLoadFromSolution } from '../../lib/unitLoad.ts'
import { useVehicleLoad } from '../../lib/useVehicleLoad.ts'
import type { UseVehicleLoadResult } from '../../lib/useVehicleLoad.ts'
import { VehiclePicker } from './VehiclePicker.tsx'
import { VehicleSummary } from './VehicleSummary.tsx'
import { hasWebGL } from '../Viewer3D.tsx'
import { casesOnVehicle, palletsOnVehicle, vehicleDoor, vehicleFrame, vehiclePlacements, MAX_VEHICLE_CASE_INSTANCES } from '../../three/vehicleScene.ts'
import { CAMERA_FILL_FRACTION, CAMERA_FOV_DEG } from '../../three/cameraFit.ts'
import { useFittedCameraPosition } from '../../three/useFittedCameraPosition.ts'
import { useEdgeGeometry } from '../../three/edges.ts'

export type VehicleViewer3DProps = {
  solution: Solution | undefined
  inputs: Inputs
  settings: VehicleSettings | null
  onSettingsChange: (value: VehicleSettings | null) => void
  unitSystem: UnitSystem
  loadKey?: string
  units?: number
  unitLabel?: 'cases' | 'units'
  isCurrent?: boolean
  vehicleQuery?: UseVehicleLoadResult
}

export function VehicleViewer3D(props: VehicleViewer3DProps) {
  // Display-unit changes must start in the updating state too, even though the canonical
  // request is unchanged. A keyed mount resets the hook's settled/debounce state.
  return <VehicleViewer key={props.unitSystem} {...props} />
}

function VehicleViewer({ solution, inputs, settings, onSettingsChange, unitSystem, loadKey, units, unitLabel = 'cases', isCurrent = true, vehicleQuery }: VehicleViewer3DProps) {
  const load = useMemo(() => solution ? unitLoadFromSolution(loadKey ?? solution.solution_key, solution, inputs.pallet, units ?? solution.cases_per_pallet) : null, [solution, inputs.pallet, loadKey, units])
  const request = useMemo<VehicleLoadInputs | null>(() => !vehicleQuery && settings && load && isCurrent ? { schema_version: 1, mode: 'vehicle_load', vehicle: settings.vehicle, loads: [load], gap_mm: settings.gap_mm, allow_rotation: settings.allow_rotation } : null, [vehicleQuery, settings, load, isCurrent])
  const ownQuery = useVehicleLoad(request)
  const query = vehicleQuery ?? ownQuery
  const current = isCurrent && query.isCurrent
  const result = current ? query.data?.loads.find(r => r.key === load?.key) : undefined
  const placements = useMemo(() => current && query.data && result ? vehiclePlacements(query.data, result.layout_key) : [], [current, query.data, result])
  const matrices = useMemo(() => solution ? casesOnVehicle(placements, { solution, inputs }) : [], [placements, solution, inputs])
  const solid = !!solution && placements.length * solution.cases_per_pallet > MAX_VEHICLE_CASE_INSTANCES
  const decks = useMemo(() => solution ? palletsOnVehicle(placements, { solution, inputs }, solid ? load?.height_mm ?? 0 : undefined) : [], [placements, solution, inputs, solid, load?.height_mm])
  return <div className="vehicle-viewer3d">
    <VehiclePicker value={settings} onChange={onSettingsChange} unitSystem={unitSystem} />
    {!settings ? <div data-testid="vehicle-empty" className="viewer3d-empty" style={{ borderStyle: 'dashed', borderWidth: '2px', borderColor: 'var(--border, #8a8178)', padding: '2rem', minHeight: '10rem' }}>Pick a vehicle to see how many pallets fit</div> : <>
      {query.error ? <p role="alert">{query.error.message}</p> : load ? <VehicleSummary result={result} load={load} settings={settings} unitSystem={unitSystem} unitLabel={unitLabel} isCurrent={current} /> : <p className="viewer3d-empty">Select a solution to see it on the vehicle.</p>}
      {solid && <p>More than 50,000 cases; showing solid unit loads.</p>}
      <p>Door end marked in amber.</p>
      {hasWebGL() ? <div id="vehicle-viewer3d" className="viewer3d-canvas-wrap"><Canvas gl={{ preserveDrawingBuffer: true }}>
        <ambientLight intensity={0.7} /><directionalLight position={[10, 15, 10]} intensity={0.8} />
        <VehicleCamera vehicle={settings.vehicle} />
        <WireBox vehicle={settings.vehicle} />
        <VehicleInstances matrices={decks} color="#8a6d3b" />
        <VehicleInstances matrices={matrices} color="#c8a876" />
      </Canvas></div> : <p className="viewer3d-empty">3D view needs WebGL, which isn't available in this browser.</p>}
    </>}
  </div>
}

const DIRECTION: [number, number, number] = [1.4, 1.2, 1.8]
function VehicleCamera({ vehicle }: { vehicle: Vehicle }) {
  const ref = useRef<Camera>(null)
  const { target, spans } = vehicleFrame(vehicle)
  const position = useFittedCameraPosition(ref, target, DIRECTION, spans, CAMERA_FOV_DEG, CAMERA_FILL_FRACTION)
  return <><PerspectiveCamera ref={ref} makeDefault fov={CAMERA_FOV_DEG} position={position} /><OrbitControls target={target} makeDefault /></>
}

function VehicleInstances({ matrices, color }: { matrices: Matrix4[]; color: string }) {
  const ref = useRef<InstancedMesh>(null)
  const packed = useMemo(() => new Float32Array(matrices.flatMap(m => m.elements)), [matrices])
  const edges = useEdgeGeometry(packed)
  useLayoutEffect(() => {
    if (!ref.current) return
    matrices.forEach((m, i) => ref.current!.setMatrixAt(i, m))
    ref.current.instanceMatrix.needsUpdate = true
    ref.current.computeBoundingSphere()
  }, [matrices])
  if (!matrices.length) return null
  return <><instancedMesh key={matrices.length} ref={ref} args={[undefined, undefined, matrices.length]}><boxGeometry args={[1, 1, 1]} /><meshStandardMaterial color={color} polygonOffset polygonOffsetFactor={1} polygonOffsetUnits={1} /></instancedMesh><lineSegments geometry={edges}><lineBasicMaterial color="#2a2420" /></lineSegments></>
}

function WireBox({ vehicle }: { vehicle: Vehicle }) {
  const d = vehicle.inside_mm
  const door = vehicleDoor(vehicle)
  const outline = useMemo(() => {
    const box = new BoxGeometry(d.length / 1000, d.height / 1000, d.width / 1000)
    const edges = new EdgesGeometry(box)
    box.dispose()
    return edges
  }, [d.length, d.height, d.width])
  const doorOutline = useMemo(() => {
    const box = new BoxGeometry(0, door.dz_mm / 1000, door.dy_mm / 1000)
    const edges = new EdgesGeometry(box)
    box.dispose()
    return edges
  }, [door.dz_mm, door.dy_mm])
  useDispose(outline)
  useDispose(doorOutline)
  return <><lineSegments geometry={outline} position={[d.length / 2000, d.height / 2000, d.width / 2000]}><lineBasicMaterial color="#6b625a" /></lineSegments><lineSegments geometry={doorOutline} position={[door.x_mm / 1000, door.dz_mm / 2000, d.width / 2000]}><lineBasicMaterial color="#e0923a" /></lineSegments></>
}

function useDispose(geometry: BufferGeometry) {
  useLayoutEffect(() => () => geometry.dispose(), [geometry])
}
