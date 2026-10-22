import type { Candidate, CaseDesignInputs } from '../lib/caseSchema.ts'
import type { Upright } from '../lib/schema.ts'

export type Product = CaseDesignInputs['product']
export type CaseSpec = CaseDesignInputs['case']

/** An axis-aligned mm box: `x_mm/y_mm/z_mm` is the min corner, `dx_mm/dy_mm/dz_mm` the size
 * (mirrors slice 1's `x_mm/y_mm/dx_mm/dy_mm` placement shape, extended with a z axis). */
export type Box3 = { x_mm: number; y_mm: number; z_mm: number; dx_mm: number; dy_mm: number; dz_mm: number }
export type Placement3 = Box3

export type CaseScene = {
  /** One box per product unit, positioned on the `nx × ny × nz` grid inside the case. */
  products: Placement3[]
  /** 6 slabs of board caliper thickness forming the outside (case) box. */
  walls: Box3[]
  /** `(nx-1)` slabs splitting columns plus `(ny-1)` slabs splitting rows; empty when disabled. */
  dividers: Box3[]
  /** The outside case dims, for camera framing (same shape as `Candidate['outside_mm']`). */
  bounds: { length_mm: number; width_mm: number; height_mm: number }
}

/** The product's mm length along a given case axis label ("L"/"W"/"H" per `arrangement.product_axes`). */
function productDim(product: Product, axis: Upright): number {
  switch (axis) {
    case 'L':
      return product.length_mm
    case 'W':
      return product.width_mm
    case 'H':
      return product.height_mm
  }
}

/**
 * Builds the `nx × ny × nz` product grid, the 6 wall slabs and the divider slabs (§4.3,
 * criterion 1) for one candidate's "In case" 3D view. All mm, in the case's own inside-box
 * coordinate frame: the inside box's near corner is the origin `(0,0,0)`, so a product at
 * grid index `(nx-1, ny-1, nz-1)` sits at `((nx-1)·px, (ny-1)·py, (nz-1)·pz)`. Walls and
 * dividers only need the candidate's already-derived `inside_mm`/`outside_mm` (§4.3's inside
 * and outside formulas are not recomputed here) plus the board caliper and divider thickness.
 */
export function buildCaseScene(c: Candidate, product: Product, caseSpec: CaseSpec): CaseScene {
  const { nx, ny, nz, product_axes } = c.arrangement
  const [axisX, axisY, axisZ] = product_axes
  const px = productDim(product, axisX)
  const py = productDim(product, axisY)
  const pz = productDim(product, axisZ)

  const products: Placement3[] = []
  for (let iz = 0; iz < nz; iz++) {
    for (let iy = 0; iy < ny; iy++) {
      for (let ix = 0; ix < nx; ix++) {
        products.push({ x_mm: ix * px, y_mm: iy * py, z_mm: iz * pz, dx_mm: px, dy_mm: py, dz_mm: pz })
      }
    }
  }

  const insideL = c.inside_mm.length
  const insideW = c.inside_mm.width
  const insideH = c.inside_mm.height
  const outsideL = c.outside_mm.length
  const outsideW = c.outside_mm.width
  const outsideH = c.outside_mm.height
  const caliper = caseSpec.board.caliper_mm

  // Walls are drawn at the board's caliper thickness regardless of the actual (possibly
  // asymmetric, multi-ply) allowance each axis used to derive outside_mm — this is a visual
  // shell, not a re-derivation of §4.3's allowance math. The outside box is centred on the
  // inside box per axis (half the inside→outside gap padded on each side).
  const padL = (outsideL - insideL) / 2
  const padW = (outsideW - insideW) / 2
  const padH = (outsideH - insideH) / 2
  const minX = -padL
  const minY = -padW
  const minZ = -padH
  const maxX = insideL + padL
  const maxY = insideW + padW
  const maxZ = insideH + padH

  const walls: Box3[] = [
    { x_mm: minX, y_mm: minY, z_mm: minZ, dx_mm: outsideL, dy_mm: outsideW, dz_mm: caliper }, // bottom
    { x_mm: minX, y_mm: minY, z_mm: maxZ - caliper, dx_mm: outsideL, dy_mm: outsideW, dz_mm: caliper }, // top
    { x_mm: minX, y_mm: minY, z_mm: minZ, dx_mm: caliper, dy_mm: outsideW, dz_mm: outsideH }, // left
    { x_mm: maxX - caliper, y_mm: minY, z_mm: minZ, dx_mm: caliper, dy_mm: outsideW, dz_mm: outsideH }, // right
    { x_mm: minX, y_mm: minY, z_mm: minZ, dx_mm: outsideL, dy_mm: caliper, dz_mm: outsideH }, // front
    { x_mm: minX, y_mm: maxY - caliper, z_mm: minZ, dx_mm: outsideL, dy_mm: caliper, dz_mm: outsideH }, // back
  ]

  const dividers: Box3[] = []
  if (caseSpec.dividers.enabled) {
    const d = caseSpec.dividers.thickness_mm
    // (nx-1) vertical cell walls perpendicular to x, each spanning the full inside width/height.
    for (let k = 1; k < nx; k++) {
      dividers.push({ x_mm: k * px - d / 2, y_mm: 0, z_mm: 0, dx_mm: d, dy_mm: insideW, dz_mm: insideH })
    }
    // (ny-1) vertical cell walls perpendicular to y, each spanning the full inside length/height.
    for (let k = 1; k < ny; k++) {
      dividers.push({ x_mm: 0, y_mm: k * py - d / 2, z_mm: 0, dx_mm: insideL, dy_mm: d, dz_mm: insideH })
    }
  }

  return {
    products,
    walls,
    dividers,
    bounds: { length_mm: outsideL, width_mm: outsideW, height_mm: outsideH },
  }
}

export type CaseBox3Bounds = { minX: number; maxX: number; minY: number; maxY: number; minZ: number; maxZ: number }

/** Bounding box (mm, inside-box coordinate frame) of the outside case shell — the union of
 * the wall slabs. Used to centre the "In case" camera (mirrors slice 1's `viewBounds`). */
export function outsideBoxBounds(scene: CaseScene): CaseBox3Bounds {
  let minX = Infinity
  let maxX = -Infinity
  let minY = Infinity
  let maxY = -Infinity
  let minZ = Infinity
  let maxZ = -Infinity
  for (const w of scene.walls) {
    minX = Math.min(minX, w.x_mm)
    maxX = Math.max(maxX, w.x_mm + w.dx_mm)
    minY = Math.min(minY, w.y_mm)
    maxY = Math.max(maxY, w.y_mm + w.dy_mm)
    minZ = Math.min(minZ, w.z_mm)
    maxZ = Math.max(maxZ, w.z_mm + w.dz_mm)
  }
  return { minX, maxX, minY, maxY, minZ, maxZ }
}

/**
 * Column-major 4×4 scale+translate instance matrices (metres, identity rotation — mirrors
 * `instances.ts`'s `buildMatrices` layout) for a list of mm boxes, centred on `center` (mm)
 * and mapped to three.js axes: X = case length (`x_mm`), Y = case height (`z_mm`, up), Z =
 * case width (`y_mm`).
 */
export function toInstanceMatrices(boxes: Box3[], center: { x_mm: number; y_mm: number; z_mm: number }): Float32Array {
  const out = new Float32Array(boxes.length * 16)
  let offset = 0
  for (const b of boxes) {
    out[offset] = b.dx_mm / 1000
    out[offset + 5] = b.dz_mm / 1000
    out[offset + 10] = b.dy_mm / 1000
    out[offset + 12] = (b.x_mm + b.dx_mm / 2 - center.x_mm) / 1000
    out[offset + 13] = (b.z_mm + b.dz_mm / 2 - center.z_mm) / 1000
    out[offset + 14] = (b.y_mm + b.dy_mm / 2 - center.y_mm) / 1000
    out[offset + 15] = 1
    offset += 16
  }
  return out
}
