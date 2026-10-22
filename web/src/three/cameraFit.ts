/**
 * Perspective- and aspect-correct camera framing (V1 fix round 2, controller finding 1):
 * round 1's fit (`projectedHalfHeight` + `fitDistance`) only guaranteed the box's vertical
 * extent filled a target fraction of frame HEIGHT, using an orthographic-style "projected
 * half-height" that ignores perspective (near corners project larger than far corners at
 * the same world offset) and ignores the canvas's aspect ratio entirely (so a narrow
 * viewport's horizontal fov, which is narrower than its vertical fov, could clip the box's
 * side corners even though the vertical fit looked fine) — this is what clipped the bottom
 * corner of the case. This module instead projects all 8 corners of the outer box through
 * the ACTUAL perspective camera (true per-corner distance, true horizontal fov derived from
 * `aspect`) and binary-searches the camera distance so the worst-case corner — not just the
 * vertical midline — lands at the target fill fraction, with the same margin on every side.
 */

/** Degrees → the default `THREE.PerspectiveCamera` field of view (matches the field of
 * view both `CaseCanvas` and `CameraRig` leave implicit today — passing it explicitly
 * keeps the un-fitted (legacy) camera position byte-identical). */
export const CAMERA_FOV_DEG = 50

/** Target NDC fill for the fitted camera's worst-case corner (controller: "fills ~70-80%
 * of the frame"); comfortably inside the [0.6, 0.85] band every fitted shape/aspect must
 * land in, with margin to the frustum edge (|ndc| = 1) on every side. */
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
 * camera). Built from the 8 corners of an axis-aligned box of the given full `spans`,
 * centred on the target, so it's correct for ANY box aspect ratio and any oblique angle —
 * unlike a bounding-sphere radius (built from the diagonal), which overshoots for
 * elongated boxes. This is an orthographic-style estimate (no per-corner distance, no
 * aspect) — kept only as the binary search's starting seed in `fitCameraPosition`, not as
 * the final fit (see module doc: it's what under-fit round 1's frustum check).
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
 * vertical field of view `fovDeg` degrees. Orthographic-style (no per-corner perspective,
 * no aspect) — used only to seed `fitCameraPosition`'s binary search, not as the final fit.
 *
 * Derivation: at distance `d` the visible half-height of the frame is `d * tan(fov/2)`;
 * the content's full extent (`2 * halfExtent`) should be `fillFraction` of the full
 * visible height (`2 * d * tan(fov/2)`), so `d = halfExtent / (fillFraction * tan(fov/2))`.
 */
export function fitDistance(halfExtent: number, fovDeg: number, fillFraction: number): number {
  const halfFovRad = (fovDeg / 2) * (Math.PI / 180)
  return halfExtent / (fillFraction * Math.tan(halfFovRad))
}

/** Camera-relative basis (forward/right/up) for a camera at `camPos` looking at `target`,
 * world up `+Y` — the same convention `projectedHalfHeight` uses, shared here so both the
 * legacy seed and the real per-corner projection agree on "up"/"right". */
function cameraBasis(
  camPos: [number, number, number],
  target: [number, number, number],
): { forward: [number, number, number]; right: [number, number, number]; up: [number, number, number] } {
  const forward = normalize([target[0] - camPos[0], target[1] - camPos[1], target[2] - camPos[2]])
  const worldUp: [number, number, number] = [0, 1, 0]
  let right = normalize(cross(forward, worldUp))
  if (right[0] === 0 && right[1] === 0 && right[2] === 0) {
    right = [1, 0, 0]
  }
  const up = cross(right, forward)
  return { forward, right, up }
}

/**
 * Projects all 8 corners of an axis-aligned box (full `spans`, centred on `target`)
 * through a TRUE perspective camera at `camPos` with vertical field of view `fovDeg` and
 * canvas `aspect` (width/height) — horizontal fov derived as `2*atan(tan(vfov/2)*aspect)`,
 * matching three.js's own `PerspectiveCamera` convention (vertical fov is the fixed prop;
 * horizontal follows from aspect). Each corner's NDC is computed from its OWN distance to
 * the camera (`view-space forward`), not a single camera-to-target distance, so near
 * corners correctly read larger than far corners. A corner behind the camera (at or past
 * the near plane, `forward <= 0`) reports `Infinity` for both axes rather than a finite
 * but meaningless value, so callers (the binary search below) always treat it as "doesn't
 * fit" instead of silently under-fitting.
 */
export function cornerNdc(
  camPos: [number, number, number],
  target: [number, number, number],
  spans: [number, number, number],
  fovDeg: number,
  aspect: number,
): { x: number; y: number }[] {
  const { forward, right, up } = cameraBasis(camPos, target)
  const tanV = Math.tan((fovDeg / 2) * (Math.PI / 180))
  const tanH = tanV * aspect
  const half: [number, number, number] = [spans[0] / 2, spans[1] / 2, spans[2] / 2]

  const corners: { x: number; y: number }[] = []
  for (const sx of [-1, 1]) {
    for (const sy of [-1, 1]) {
      for (const sz of [-1, 1]) {
        const corner: [number, number, number] = [target[0] + sx * half[0], target[1] + sy * half[1], target[2] + sz * half[2]]
        const v: [number, number, number] = [corner[0] - camPos[0], corner[1] - camPos[1], corner[2] - camPos[2]]
        const vf = v[0] * forward[0] + v[1] * forward[1] + v[2] * forward[2]
        if (vf <= 1e-9) {
          corners.push({ x: Infinity, y: Infinity })
          continue
        }
        const vr = v[0] * right[0] + v[1] * right[1] + v[2] * right[2]
        const vu = v[0] * up[0] + v[1] * up[1] + v[2] * up[2]
        corners.push({ x: vr / (vf * tanH), y: vu / (vf * tanV) })
      }
    }
  }
  return corners
}

/** The largest `|x|` or `|y|` NDC across all 8 projected corners (`cornerNdc`) — the
 * single number the fit's binary search drives to the target fill fraction. */
export function maxAbsNdc(camPos: [number, number, number], target: [number, number, number], spans: [number, number, number], fovDeg: number, aspect: number): number {
  let m = 0
  for (const c of cornerNdc(camPos, target, spans, fovDeg, aspect)) {
    m = Math.max(m, Math.abs(c.x), Math.abs(c.y))
  }
  return m
}

/**
 * Camera position that frames a box of the given full `spans`, centred on `target`,
 * viewed along `direction` (not necessarily unit length — only its orientation
 * matters), so that EVERY one of its 8 corners projects inside the frustum with margin:
 * binary-searches the camera distance along the fixed `direction` until the worst-case
 * corner's NDC (`maxAbsNdc`, true perspective + `aspect`-derived horizontal fov) equals
 * `fillFraction`. Unlike round 1's vertical-only, orthographic-style fit, this accounts
 * for near corners projecting larger than far corners and for the canvas's actual aspect
 * ratio, so it never clips a corner the old fit missed.
 *
 * Used by both `CaseCanvas` ("In case") and `CameraRig`'s fitted "On pallet" path with the
 * same oblique direction the old hard-coded multiplier used, so only the distance — not
 * the viewing angle — changes from round 1.
 */
export function fitCameraPosition(
  target: [number, number, number],
  direction: [number, number, number],
  spans: [number, number, number],
  fovDeg: number,
  aspect: number,
  fillFraction: number,
): [number, number, number] {
  const dirUnit = normalize(direction)
  const posAt = (distance: number): [number, number, number] => [
    target[0] + dirUnit[0] * distance,
    target[1] + dirUnit[1] * distance,
    target[2] + dirUnit[2] * distance,
  ]
  const ndcAt = (distance: number): number => maxAbsNdc(posAt(distance), target, spans, fovDeg, aspect)

  // Seed from round 1's vertical-only estimate — a good starting point, refined below into
  // an exact bracket (ndcAt(lo) > fillFraction >= ndcAt(hi)) for the binary search. ndcAt is
  // monotonically decreasing in distance (moving the camera straight back along a fixed
  // viewing axis only ever shrinks the projection), so a bracket search terminates reliably.
  const seed = Math.max(fitDistance(projectedHalfHeight(spans, direction), fovDeg, fillFraction), 1e-6)

  let hi = seed
  for (let i = 0; i < 100 && ndcAt(hi) > fillFraction; i++) hi *= 2

  let lo = hi / 2
  for (let i = 0; i < 100 && lo > 1e-9 && ndcAt(lo) <= fillFraction; i++) lo /= 2
  lo = Math.max(lo, 1e-9)

  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2
    if (ndcAt(mid) > fillFraction) lo = mid
    else hi = mid
  }

  return posAt(hi)
}
