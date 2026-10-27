import { Matrix4 } from 'three'
import type { Candidate, CaseDesignInputs } from '../lib/caseSchema.ts'
import type { CandidateV3 } from '../lib/caseSchemaV3.ts'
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
  inners: Box3[]
  productsHidden: boolean
  /** 6 slabs of board caliper thickness forming the outside (case) box. */
  walls: Box3[]
  /** `(nx-1)` slabs splitting columns plus `(ny-1)` slabs splitting rows; empty when disabled. */
  dividers: Box3[]
  /** The outside case dims, for camera framing (same shape as `Candidate['outside_mm']`). */
  bounds: { length_mm: number; width_mm: number; height_mm: number }
}

/** The product's mm length along a given case axis label ("L"/"W"/"H" per `arrangement.product_axes`). */
function productDim(product: Pick<Product, 'length_mm' | 'width_mm' | 'height_mm'>, axis: Upright): number {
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
export type CaseSceneCandidate = Pick<Candidate, 'arrangement' | 'inside_mm' | 'outside_mm'> & Partial<Pick<CandidateV3, 'inner' | 'case_arrangement'>>

export const MAX_PRODUCT_INSTANCES = 20000
const AXIS_INDEX = { L: 0, W: 1, H: 2 } as const

export function innerBoxes(c: CaseSceneCandidate): Box3[] {
  if (!c.inner || !c.case_arrangement) return []
  const { nx, ny, nz, inner_axes } = c.case_arrangement
  const d = c.inner.outside_mm
  const dims = [d.length, d.width, d.height]
  const [dx, dy, dz] = inner_axes.map(a => dims[AXIS_INDEX[a]]!)
  const boxes: Box3[] = []
  for (let z = 0; z < nz; z++) for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
    boxes.push({ x_mm: x * dx!, y_mm: y * dy!, z_mm: z * dz!, dx_mm: dx!, dy_mm: dy!, dz_mm: dz! })
  }
  return boxes
}

/** Product dimensions are input data, not part of the result candidate. Permute both the
 * local grid and its board padding into the case's inner orientation. Fixed boxes can
 * contain unused grid cells; draw only the declared number of units. */
function innerProducts(c: CaseSceneCandidate, product: Product): Box3[] {
  if (!c.inner || !c.case_arrangement) return []
  const a = c.inner.arrangement
  const ca = c.case_arrangement
  if (ca.nx * ca.ny * ca.nz * a.units > MAX_PRODUCT_INSTANCES) return []
  const dims = a.product_axes.map(axis => productDim(product, axis))
  const inside = c.inner.inside_mm
  const outside = c.inner.outside_mm
  const padding = [(outside.length - inside.length) / 2, (outside.width - inside.width) / 2, (outside.height - inside.height) / 2]
  const indices = ca.inner_axes.map(axis => AXIS_INDEX[axis])
  const out: Box3[] = []
  const count = Math.min(a.units, a.nx * a.ny * a.nz)
  for (const box of innerBoxes(c)) {
    for (let n = 0; n < count; n++) {
      const x = n % a.nx
      const y = Math.floor(n / a.nx) % a.ny
      const z = Math.floor(n / (a.nx * a.ny))
      const local = [x * dims[0]!, y * dims[1]!, z * dims[2]!].map((v, i) => v + padding[i]!)
      out.push({ x_mm: box.x_mm + local[indices[0]!]!, y_mm: box.y_mm + local[indices[1]!]!, z_mm: box.z_mm + local[indices[2]!]!, dx_mm: dims[indices[0]!]!, dy_mm: dims[indices[1]!]!, dz_mm: dims[indices[2]!]! })
    }
  }
  return out
}

export function productsInInners(c: CaseSceneCandidate, product: Product): Matrix4[] {
  return boxMatrices(innerProducts(c, product))
}

export function boxMatrices(boxes: Box3[]): Matrix4[] {
  return boxes.map(b => new Matrix4().makeScale(b.dx_mm / 1000, b.dz_mm / 1000, b.dy_mm / 1000).setPosition((b.x_mm + b.dx_mm / 2) / 1000, (b.z_mm + b.dz_mm / 2) / 1000, (b.y_mm + b.dy_mm / 2) / 1000))
}

export function buildCaseScene(c: CaseSceneCandidate, product: Product, caseSpec: CaseSpec): CaseScene {
  const { nx, ny, nz } = c.inner && c.case_arrangement ? c.case_arrangement : c.arrangement
  const axes = c.inner && c.case_arrangement ? c.case_arrangement.inner_axes : c.arrangement.product_axes
  const item = c.inner ? { length_mm: c.inner.outside_mm.length, width_mm: c.inner.outside_mm.width, height_mm: c.inner.outside_mm.height } : product
  const [px, py, pz] = axes.map(axis => productDim(item, axis)) as [number, number, number]

  const products: Placement3[] = c.inner ? innerProducts(c, product) : []
  for (let iz = 0; !c.inner && iz < nz; iz++) {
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
    inners: innerBoxes(c),
    productsHidden: !!c.inner && products.length === 0,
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
