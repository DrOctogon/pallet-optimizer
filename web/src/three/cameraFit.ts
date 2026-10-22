/**
 * Perspective-camera framing (V1 fix round 1, controller finding 1): both the Case
 * Designer's "In case" view (`CaseViewer3D.tsx`) and its "On pallet" view (reusing
 * slice 1's `Viewer3D`/`CameraRig`) positioned the camera at a fixed multiple of the
 * content's bounding-box span (`maxDim * [1.4, 1.2, 1.8]`), which only fills ~25-60% of
 * the frame height regardless of viewport — the multiplier was never actually derived
 * from the camera's field of view. This module computes the camera distance a
 * perspective camera needs so content of a given size fills a target fraction of the
 * frame, independent of the viewing angle.
 */

/** Degrees → the default `THREE.PerspectiveCamera` field of view (matches the field of
 * view both `CaseCanvas` and `CameraRig` leave implicit today — passing it explicitly
 * keeps the un-fitted (legacy) camera position byte-identical). */
export const CAMERA_FOV_DEG = 50

/** Target vertical frame fill for the fitted camera (controller: "fills ~70-80% of the
 * frame"); the midpoint leaves headroom on both sides of that range. */
export const CAMERA_FILL_FRACTION = 0.75

function cross(a: [number, number, number], b: [number, number, number]): [number, number, number] {
  return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

function normalize(v: [number, number, number]): [number, number, number] {
  const len = Math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) || 1
  return [v[0] / len, v[1] / len, v[2] / len]
}

/**
 * The box's true half-height as it actually projects onto a camera's screen-up axis for
 * a given oblique viewing `direction` (the vector from the look-at target to the
 * camera — the same convention `fitCameraPosition` and the old hard-coded `[1.4, 1.2,
 * 1.8]` multiplier used). Built from the 8 corners of an axis-aligned box of the given
 * full `spans`, centred on the target, so it's correct for ANY box aspect ratio and any
 * oblique angle — unlike a bounding-sphere radius (built from the diagonal), which is
 * angle-invariant but overshoots for elongated boxes (most of the diagonal doesn't
 * actually point toward the camera's "up"), under-filling the frame.
 *
 * World up is assumed to be `+Y` (three.js's default camera `up` and this app's Y-up
 * scene convention everywhere else).
 */
export function projectedHalfHeight(spans: [number, number, number], direction: [number, number, number]): number {
  const forward = normalize([-direction[0], -direction[1], -direction[2]])
  const worldUp: [number, number, number] = [0, 1, 0]
  let right = normalize(cross(forward, worldUp))
  if (right[0] === 0 && right[1] === 0 && right[2] === 0) {
    // `forward` parallel to world up (a dead-on top/bottom view) — any perpendicular
    // axis works as "right"; this app never actually hits this case (the oblique
    // direction always has a non-zero horizontal component), but keeps the function
    // total instead of dividing by zero.
    right = [1, 0, 0]
  }
  const camUp = cross(right, forward)

  const half: [number, number, number] = [spans[0] / 2, spans[1] / 2, spans[2] / 2]
  let maxAbsV = 0
  for (const sx of [-1, 1]) {
    for (const sy of [-1, 1]) {
      for (const sz of [-1, 1]) {
        const v = sx * half[0] * camUp[0] + sy * half[1] * camUp[1] + sz * half[2] * camUp[2]
        maxAbsV = Math.max(maxAbsV, Math.abs(v))
      }
    }
  }
  return maxAbsV
}

/**
 * Camera distance (same units as `halfExtent`) so content with vertical half-extent
 * `halfExtent` fills `fillFraction` of the vertical frame for a perspective camera with
 * vertical field of view `fovDeg` degrees.
 *
 * Derivation: at distance `d` the visible half-height of the frame is `d * tan(fov/2)`;
 * the content's full extent (`2 * halfExtent`) should be `fillFraction` of the full
 * visible height (`2 * d * tan(fov/2)`), so `d = halfExtent / (fillFraction * tan(fov/2))`.
 */
export function fitDistance(halfExtent: number, fovDeg: number, fillFraction: number): number {
  const halfFovRad = (fovDeg / 2) * (Math.PI / 180)
  return halfExtent / (fillFraction * Math.tan(halfFovRad))
}

/**
 * Camera position that frames a box of the given full `spans`, centred on `target`,
 * viewed along `direction` (not necessarily unit length — only its orientation
 * matters), so the box fills `fillFraction` of the vertical frame at field of view
 * `fovDeg`. Used by both `CaseCanvas` (In case) and `CameraRig`'s fitted "On pallet"
 * path with the same oblique direction (`[1.4, 1.2, 1.8]`) the old hard-coded
 * multiplier used, so only the distance — not the viewing angle — changes.
 */
export function fitCameraPosition(
  target: [number, number, number],
  direction: [number, number, number],
  spans: [number, number, number],
  fovDeg: number,
  fillFraction: number,
): [number, number, number] {
  const halfExtent = projectedHalfHeight(spans, direction)
  const distance = fitDistance(halfExtent, fovDeg, fillFraction)
  const dirLen = Math.sqrt(direction[0] ** 2 + direction[1] ** 2 + direction[2] ** 2) || 1
  const scale = distance / dirLen
  return [target[0] + direction[0] * scale, target[1] + direction[1] * scale, target[2] + direction[2] * scale]
}
