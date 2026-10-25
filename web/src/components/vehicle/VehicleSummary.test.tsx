import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { VehicleSummary } from './VehicleSummary.tsx'
import { VEHICLE_PRESETS } from '../../lib/vehicleDefaults.ts'
import type { VehicleLoadResult, VehicleSettings, UnitLoad } from '../../lib/vehicleSchema.ts'

afterEach(cleanup)
const settings: VehicleSettings = { vehicle: VEHICLE_PRESETS.find(v => v.key === 'us-53-van')!, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
const load: UnitLoad = { key: 'starter', length_mm: 1219.2, width_mm: 1016, height_mm: 1422.4, gross_weight_kg: 520.72, units: 50 }
const result: VehicleLoadResult['loads'][number] = { key: 'starter', count: 30, floor_count: 30, payload_count: 34, units_per_vehicle: 1500, limiting: 'floor', reason: null, turned_count: 30, orientations: 'both', payload_used_kg: 15621.6, payload_used_frac: 0.861, floor_used_frac: 0.9, cube_used_frac: 0.5, layout_key: 'starter:30' }

describe('VehicleSummary', () => {
  it('uses the exact starter summary and result payload rather than recomputing it', () => {
    render(<VehicleSummary result={result} load={load} settings={settings} unitSystem="metric" />)
    expect(screen.getByText('30 pallets · 50 cases each · 1,500 cases · payload 15,622 of 18,144 kg (86%) · limited by floor · 30 of 30 pallets turned to fit more')).toBeInTheDocument()
  })
  it('omits the turned clause at zero and supports product units and imperial payload', () => {
    render(<VehicleSummary result={{ ...result, turned_count: 0 }} load={load} settings={settings} unitSystem="imperial" unitLabel="units" />)
    expect(screen.queryByText(/turned to fit more/)).not.toBeInTheDocument()
    expect(screen.getByText(/50 units each/)).toHaveTextContent(/of 40,000 lb/)
  })
  it('never shows stale counts while updating', () => {
    render(<VehicleSummary result={result} load={load} settings={settings} unitSystem="metric" isCurrent={false} />)
    expect(screen.getByRole('status')).toHaveTextContent(/updating/i)
    expect(screen.queryByText(/30 pallets/)).not.toBeInTheDocument()
  })
  it.each([
    ['TOO_TALL', { height_mm: 2800 }, 'This load is 2,800 mm tall; the vehicle is 2,743 mm inside.'],
    ['DOOR_TOO_LOW', { height_mm: 2450 }, 'This load is 2,450 mm tall; the door opening is 2,388 mm.'],
    ['DOOR_TOO_NARROW', { length_mm: 2400, width_mm: 2450 }, "This load is 2,400 × 2,450 mm; the door is 2,340 mm wide, so it can't go in either way round."],
    ['FOOTPRINT_TOO_FINE', { length_mm: 300, width_mm: 301.3 }, "This load's footprint is too small to plan on this vehicle floor (about 2,916 positions along the floor; the limit is 1,220)."],
  ] as const)('explains %s with the actual dimensions', (reason, overrides, text) => {
    render(<VehicleSummary result={{ ...result, count: 0, layout_key: null, reason }} load={{ ...load, ...overrides }} settings={reason === 'DOOR_TOO_NARROW' ? { ...settings, vehicle: VEHICLE_PRESETS[0]! } : settings} unitSystem="metric" />)
    expect(screen.getByText(text)).toBeInTheDocument()
  })
})
