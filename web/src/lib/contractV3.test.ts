import { describe, expect, it } from 'vitest'
import { caseDesignInputsV3Schema, caseDesignResultV3Schema } from './caseSchemaV3.ts'
import { vehicleLoadInputsSchema, vehicleLoadResultSchema } from './vehicleSchema.ts'
import { PAPERBOARDS } from './paperboardDefaults.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import caseRequestV3 from '../../../docs/contract/case-design-request.v3.example.json'
import caseResultV3 from '../../../docs/contract/case-design-result.v3.example.json'
import catalogV3 from '../../../docs/contract/catalog.v3.json'
import vehicleLoadRequest from '../../../docs/contract/vehicle-load-request.v1.example.json'
import vehicleLoadResult from '../../../docs/contract/vehicle-load-result.v1.example.json'

describe('v3 case-design contract', () => {
  it('parses the committed contract request as valid CaseDesignInputsV3', () => {
    expect(() => caseDesignInputsV3Schema.parse(caseRequestV3)).not.toThrow()
  })

  it('parses the committed contract result as a valid CaseDesignResultV3', () => {
    const parsed = caseDesignResultV3Schema.parse(caseResultV3)
    expect(parsed.schema_version).toBe(3)
    expect(parsed.candidates.length).toBeGreaterThan(0)
    // Rank 1 is the best-ranked candidate (metrics.sort_key order), and it carries a
    // Designed inner — the candidate_key shape this request exists to exercise
    // (spec §5.1 step 2 / §5.4 "<inner key>#<case key>").
    expect(parsed.candidates[0]?.rank).toBe(1)
    expect(parsed.candidates[0]?.inner).not.toBeNull()
    expect(parsed.candidates[0]?.candidate_key).toContain('#')
  })
})

describe('vehicle-load v1 contract', () => {
  it('parses the committed contract request as valid VehicleLoadInputs', () => {
    expect(() => vehicleLoadInputsSchema.parse(vehicleLoadRequest)).not.toThrow()
  })

  it('parses the committed contract result as a valid VehicleLoadResult', () => {
    const parsed = vehicleLoadResultSchema.parse(vehicleLoadResult)
    expect(parsed.schema_version).toBe(1)
    // Two distinct footprints (GMA + a second, EUR1, load) exercise the plural
    // loads/layouts shape (spec §6.2).
    expect(parsed.loads).toHaveLength(2)
    expect(Object.keys(parsed.layouts)).toHaveLength(2)
    for (const load of parsed.loads) {
      expect(load.count).toBeGreaterThan(0)
      expect(load.layout_key).not.toBeNull()
    }
  })
})

describe('catalog.v3.json', () => {
  it('paperboards deep-equals paperboardDefaults.ts PAPERBOARDS', () => {
    expect(catalogV3.paperboards).toEqual(PAPERBOARDS)
  })

  it('vehicles deep-equals vehicleDefaults.ts VEHICLE_PRESETS', () => {
    expect(catalogV3.vehicles).toEqual(VEHICLE_PRESETS)
  })

  it('styles has one entry per inner style, key/label present', () => {
    expect(catalogV3.styles.map((s) => s.key)).toEqual(['rte', 'ste', 'seal_end', 'auto_bottom'])
    for (const style of catalogV3.styles) {
      expect(style.label.length).toBeGreaterThan(0)
      expect(style.description.length).toBeGreaterThan(0)
    }
  })
})
