import { z } from 'zod'

// --- Vehicle (§6.1, Wire Formats "Vehicle") --------------------------------

const vehicleKindEnum = z.enum(['container', 'trailer', 'custom'])

const vehicleInsideMmSchema = z
  .object({
    length: z.number().gte(1000).lte(20000),
    width: z.number().gte(1000).lte(3500),
    height: z.number().gte(1000).lte(4500),
  })
  .strict()

const vehicleDoorMmSchema = z
  .object({
    width: z.number().gte(500).lte(5000),
    height: z.number().gte(500).lte(5000),
  })
  .strict()

export const vehicleSchema = z
  .object({
    key: z.string(),
    name: z.string(),
    kind: vehicleKindEnum,
    inside_mm: vehicleInsideMmSchema,
    door_mm: vehicleDoorMmSchema,
    max_payload_kg: z.number().gt(0).lte(60000),
    source: z.string(),
  })
  .strict()
  .superRefine((data, ctx) => {
    if (data.door_mm.width > data.inside_mm.width) {
      ctx.addIssue({ code: 'custom', path: ['door_mm', 'width'], message: 'door_mm.width must not exceed inside_mm.width' })
    }
    if (data.door_mm.height > data.inside_mm.height) {
      ctx.addIssue({ code: 'custom', path: ['door_mm', 'height'], message: 'door_mm.height must not exceed inside_mm.height' })
    }
  })
export type Vehicle = z.infer<typeof vehicleSchema>

// --- UnitLoad, VehicleLoadInputs (§6.1) ------------------------------------

export const unitLoadSchema = z
  .object({
    key: z.string().max(120),
    length_mm: z.number().gte(300).lte(5000),
    width_mm: z.number().gte(300).lte(5000),
    height_mm: z.number().gte(1).lte(4500),
    gross_weight_kg: z.number().gt(0),
    units: z.number().int().gte(1),
  })
  .strict()
export type UnitLoad = z.infer<typeof unitLoadSchema>

export const vehicleLoadInputsSchema = z
  .object({
    schema_version: z.literal(1),
    mode: z.literal('vehicle_load'),
    vehicle: vehicleSchema,
    loads: z.array(unitLoadSchema).min(1).max(200),
    gap_mm: z.number().gte(0).lte(200),
    allow_rotation: z.boolean(),
  })
  .strict()
export type VehicleLoadInputs = z.infer<typeof vehicleLoadInputsSchema>

// --- VehicleLoadResult (§6.2) -----------------------------------------------

const limitingEnum = z.enum(['floor', 'payload', 'door', 'height'])
const vehicleLoadReasonEnum = z.enum(['DOOR_TOO_NARROW', 'DOOR_TOO_LOW', 'TOO_TALL', 'FOOTPRINT_TOO_FINE'])
const orientationsEnum = z.enum(['both', 'length_across', 'width_across'])
const vehicleFamilyEnum = z.enum(['column', 'two_block', 'pinwheel', 'guillotine', 'optimized'])

const vehiclePlacementSchema = z
  .object({
    x_mm: z.number(),
    y_mm: z.number(),
    dx_mm: z.number(),
    dy_mm: z.number(),
  })
  .strict()

const vehicleLayoutSchema = z
  .object({
    family: vehicleFamilyEnum,
    proven_optimal: z.boolean(),
    placements: z.array(vehiclePlacementSchema),
  })
  .strict()

const vehicleLoadEntrySchema = z
  .object({
    key: z.string(),
    count: z.number().int().gte(0),
    floor_count: z.number().int().gte(0),
    payload_count: z.number().int().gte(0),
    units_per_vehicle: z.number().int().gte(0),
    limiting: limitingEnum.nullable(),
    reason: vehicleLoadReasonEnum.nullable(),
    turned_count: z.number().int().gte(0),
    orientations: orientationsEnum.nullable(),
    payload_used_kg: z.number().gte(0),
    payload_used_frac: z.number().gte(0),
    floor_used_frac: z.number().gte(0),
    cube_used_frac: z.number().gte(0),
    layout_key: z.string().nullable(),
  })
  .strict()
  .superRefine((data, ctx) => {
    if (data.count === 0 && data.layout_key !== null) {
      ctx.addIssue({ code: 'custom', path: ['layout_key'], message: 'layout_key must be null when count is 0' })
    }
  })

export const vehicleLoadResultSchema = z
  .object({
    schema_version: z.literal(1),
    solver_version: z.string(),
    loads: z.array(vehicleLoadEntrySchema),
    layouts: z.record(z.string(), vehicleLayoutSchema),
    meta: z
      .object({
        distinct_footprints: z.number().int().gte(0),
        pool_degraded: z.boolean(),
        timings_ms: z.record(z.string(), z.number()),
      })
      .strict(),
  })
  .strict()
export type VehicleLoadResult = z.infer<typeof vehicleLoadResultSchema>

// --- VehicleSettings (Wire Formats; share payloads, projects, PDF) --------

export const vehicleSettingsSchema = z
  .object({
    vehicle: vehicleSchema,
    gap_mm: z.number().gte(0).lte(200),
    allow_rotation: z.boolean(),
    rank_by_vehicle: z.boolean(),
  })
  .strict()
export type VehicleSettings = z.infer<typeof vehicleSettingsSchema>
