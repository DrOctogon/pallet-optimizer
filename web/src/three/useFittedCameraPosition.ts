import { useEffect, useState } from 'react'
import type { RefObject } from 'react'
import { useThree } from '@react-three/fiber'
import type { PerspectiveCamera } from 'three'
import { fitCameraPosition } from './cameraFit.ts'

/**
 * Keeps a `<PerspectiveCamera>` positioned to fit `spans` (via `fitCameraPosition`'s true
 * perspective + aspect-correct corner fit) WITHOUT fighting `OrbitControls` (V1 fix round
 * 2, controller finding 1): the fitted position is only recomputed and re-applied,
 * imperatively via `camRef`, when `target`, `direction`, `spans`, `fovDeg` or
 * `fillFraction` actually change, or when the canvas's aspect ratio changes (`useThree().
 * size`, read here at runtime so a resized viewer re-fits) — never on an unrelated
 * re-render, so a user's orbit drag is never silently reset. The returned position is for
 * the camera's initial mount only (the `position` prop on `<PerspectiveCamera>`); every
 * later reposition goes through `camRef` directly, not through that prop, so the JSX
 * itself never re-triggers a reset on its own.
 *
 * `target`/`direction`/`spans` are decomposed into their primitive components up front and
 * never referenced as arrays again below, so the effect's dependency list is exactly the
 * primitives that actually drive it (no array-identity churn, no array-literal dependency
 * expressions for the linter to flag).
 */
export function useFittedCameraPosition(
  camRef: RefObject<PerspectiveCamera | null>,
  target: [number, number, number],
  direction: [number, number, number],
  spans: [number, number, number],
  fovDeg: number,
  fillFraction: number,
): [number, number, number] {
  const { size } = useThree()
  const aspect = size.height > 0 ? size.width / size.height : 1

  const [targetX, targetY, targetZ] = target
  const [dirX, dirY, dirZ] = direction
  const [spanX, spanY, spanZ] = spans

  const [initialPosition] = useState<[number, number, number]>(() =>
    fitCameraPosition([targetX, targetY, targetZ], [dirX, dirY, dirZ], [spanX, spanY, spanZ], fovDeg, aspect, fillFraction),
  )

  useEffect(() => {
    const cam = camRef.current
    if (!cam) return
    const [x, y, z] = fitCameraPosition([targetX, targetY, targetZ], [dirX, dirY, dirZ], [spanX, spanY, spanZ], fovDeg, aspect, fillFraction)
    cam.position.set(x, y, z)
    cam.updateProjectionMatrix()
  }, [camRef, targetX, targetY, targetZ, dirX, dirY, dirZ, spanX, spanY, spanZ, fovDeg, fillFraction, aspect])

  return initialPosition
}
