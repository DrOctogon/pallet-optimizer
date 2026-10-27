import { describe, expect, it } from 'vitest'
import { duplicateColumnMessage, parseOrderText, templateCsv, writeOrderCsv, type OrderRow } from './orderCsv.ts'

describe('parseOrderText — delimiter and quoting', () => {
  it('parses quoted fields with an embedded comma and doubled quotes', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      '"A-1","Case ""Deluxe"", 12-pack",300,200,150,12.5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows).toHaveLength(1)
    expect(result.rows[0].name).toBe('Case "Deluxe", 12-pack')
    expect(result.rows[0].lengthMm).toBe(300)
  })

  it('parses CRLF line endings', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\r\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\r\n' +
      'A-2,Case 2,100,100,100,1,10,H,,no\r\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows.map((r) => r.sku)).toEqual(['A-1', 'A-2'])
  })

  it('parses LF line endings', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows).toHaveLength(1)
  })

  it('strips a BOM at the start of the text', () => {
    const text =
      '\uFEFFsku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows[0].sku).toBe('A-1')
  })

  it('ignores trailing empty lines', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\n' +
      '\n' +
      '\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows).toHaveLength(1)
  })
})

describe('parseOrderText — European delimiters and decimal commas', () => {
  it('parses a ; delimiter with a decimal comma', () => {
    const text =
      'sku;name;length_mm;width_mm;height_mm;weight_kg;qty;orientation;max_weight_on_top_kg;top_only\n' +
      'A-1;Case;300,5;200;150;12,5;48;H;;no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows[0].lengthMm).toBe(300.5)
    expect(result.rows[0].weightKg).toBe(12.5)
  })

  it('parses a tab delimiter with a decimal comma', () => {
    const text =
      'sku\tname\tlength_mm\twidth_mm\theight_mm\tweight_kg\tqty\torientation\tmax_weight_on_top_kg\ttop_only\n' +
      'A-1\tCase\t300\t200\t150\t12,5\t48\tH\t\tno\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows[0].weightKg).toBe(12.5)
  })

  it('reports an extra column caused by an unquoted comma inside a comma-delimited file', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12,5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.rows).toHaveLength(0)
    expect(result.errors).toHaveLength(1)
    expect(result.errors[0]).toMatchObject({ row: 1 })
    expect(result.errors[0].message).toMatch(/11 columns/)
    expect(result.errors[0].message).toMatch(/header has 10/)
  })

  it('rejects 1.234,5 as a mixed decimal separator', () => {
    const text =
      'sku;name;length_mm;width_mm;height_mm;weight_kg;qty;orientation;max_weight_on_top_kg;top_only\n' +
      'A-1;Case;1.234,5;200;150;12;48;H;;no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.rows[0].lengthMm).toBeNull()
    expect(result.errors).toContainEqual({ row: 1, column: 'Length', message: 'Use a plain number like 12.5' })
  })
})

describe('parseOrderText — headers and units', () => {
  it('flags bareUnits for headers with no unit suffix and reads them in the current unit system', () => {
    const text =
      'sku,name,length,width,height,weight,qty,orientation,max_weight_on_top,top_only\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\n'
    const metric = parseOrderText(text, { unitSystem: 'metric' })
    expect(metric.bareUnits).toBe(true)
    expect(metric.rows[0].lengthMm).toBe(300)

    const imperial = parseOrderText(text, { unitSystem: 'imperial' })
    expect(imperial.bareUnits).toBe(true)
    expect(imperial.rows[0].lengthMm).toBe(7620) // 300 in * 25.4
  })

  it('converts _in and _lb columns using the exact factors (1 in = 25.4 mm, 1 lb = 0.45359237 kg)', () => {
    const text =
      'sku,name,length_in,width_in,height_in,weight_lb,qty,orientation,max_weight_on_top_lb,top_only\n' +
      'A-1,Case,10,10,10,10,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.bareUnits).toBe(false)
    expect(result.rows[0].lengthMm).toBe(254) // 10 * 25.4
    expect(result.rows[0].weightKg).toBe(4.5359237) // 10 * 0.45359237
  })

  it('reports a missing qty column and stops without parsing rows', () => {
    const text = 'sku,name,length_mm,width_mm,height_mm,weight_kg,orientation,top_only\nA-1,Case,300,200,150,12.5,H,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.rows).toEqual([])
    expect(result.missingColumns).toContain('qty')
  })

  it('lists an unrecognized header as an unknown column and ignores it', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only,color\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no,blue\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.unknownColumns).toEqual(['color'])
    expect(result.errors).toEqual([])
    expect(result.rows).toHaveLength(1)
  })
})

describe('writer / template', () => {
  const sampleRows: OrderRow[] = [
    {
      sku: 'A-1',
      name: 'Fragile, stackable',
      lengthMm: 300,
      widthMm: 200,
      heightMm: 150,
      weightKg: 12.5,
      qty: 48,
      allowedUpright: ['H'],
      maxLoadOnTopKg: null,
      topOnly: false,
    },
    {
      sku: 'A-2',
      name: 'Second',
      lengthMm: 254,
      widthMm: 254,
      heightMm: 101.6,
      weightKg: 2.268,
      qty: 24,
      allowedUpright: ['H', 'W', 'L'],
      maxLoadOnTopKg: 25,
      topOnly: true,
    },
  ]

  it('writes a BOM, CRLF line endings, explicit-unit headers and RFC 4180 quoting', () => {
    const csv = writeOrderCsv(sampleRows, 'metric')
    expect(csv.startsWith('\uFEFF')).toBe(true)
    expect(csv).toContain('\r\n')
    expect(csv).toContain('length_mm,width_mm,height_mm,weight_kg')
    expect(csv).toContain('max_weight_on_top_kg')
    expect(csv).toContain('"Fragile, stackable"')
  })

  it('templateCsv produces the header plus two sample rows', () => {
    const csv = templateCsv('metric')
    const lines = csv.replace('\uFEFF', '').trim().split('\r\n')
    expect(lines).toHaveLength(3)
    expect(lines[0]).toBe('sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only')
  })

  it('round trips writeOrderCsv through parseOrderText for metric', () => {
    const csv = writeOrderCsv(sampleRows, 'metric')
    const result = parseOrderText(csv, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.missingColumns).toEqual([])
    expect(result.bareUnits).toBe(false)
    expect(result.rows.map(({ raw: _raw, ...rest }) => rest)).toEqual(sampleRows)
  })

  it('round trips writeOrderCsv through parseOrderText for imperial', () => {
    const imperialRows: OrderRow[] = [
      { ...sampleRows[0], lengthMm: 304.8, widthMm: 203.2, heightMm: 152.4, weightKg: 4.5359237, maxLoadOnTopKg: null },
      { ...sampleRows[1], lengthMm: 254, widthMm: 254, heightMm: 101.6, weightKg: 11.33980925, maxLoadOnTopKg: 11.33980925 },
    ]
    const csv = writeOrderCsv(imperialRows, 'imperial')
    const result = parseOrderText(csv, { unitSystem: 'imperial' })
    expect(result.errors).toEqual([])
    expect(result.rows.map(({ raw: _raw, ...rest }) => rest)).toEqual(imperialRows)
  })

  it('round trips templateCsv for both unit systems', () => {
    for (const unitSystem of ['metric', 'imperial'] as const) {
      const csv = templateCsv(unitSystem)
      const result = parseOrderText(csv, { unitSystem })
      expect(result.errors).toEqual([])
      expect(result.missingColumns).toEqual([])
      expect(result.rows).toHaveLength(2)
    }
  })

  it('round trips a metric length finer than display precision exactly (R7)', () => {
    const rows: OrderRow[] = [{ ...sampleRows[0], lengthMm: 260.35 }]
    const csv = writeOrderCsv(rows, 'metric')
    const result = parseOrderText(csv, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows[0].lengthMm).toBe(260.35)
  })

  it('round trips a metric weight finer than display precision exactly (R7)', () => {
    const rows: OrderRow[] = [{ ...sampleRows[0], weightKg: 12.34567 }]
    const csv = writeOrderCsv(rows, 'metric')
    const result = parseOrderText(csv, { unitSystem: 'metric' })
    expect(result.errors).toEqual([])
    expect(result.rows[0].weightKg).toBe(12.34567)
  })

  it('round trips the same fine length/weight through imperial within 1 µm / 1 mg (R7)', () => {
    const rows: OrderRow[] = [{ ...sampleRows[0], lengthMm: 260.35, weightKg: 12.34567 }]
    const csv = writeOrderCsv(rows, 'imperial')
    const result = parseOrderText(csv, { unitSystem: 'imperial' })
    expect(result.errors).toEqual([])
    expect(Math.abs(result.rows[0].lengthMm! - 260.35)).toBeLessThanOrEqual(0.001)
    expect(Math.abs(result.rows[0].weightKg! - 12.34567)).toBeLessThanOrEqual(0.000001)
  })
})

describe('duplicate headers (R8)', () => {
  it('stops the import when a header is recognized twice and names the field', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,1,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.rows).toEqual([])
    expect(result.duplicateColumns).toEqual(['qty'])
    expect(duplicateColumnMessage(result.duplicateColumns[0])).toBe('Column qty appears twice.')
  })

  it('reports no duplicate columns when every header is unique', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.duplicateColumns).toEqual([])
  })
})

describe('orientation and top_only cell parsing', () => {
  function rowWith(orientation: string, topOnly: string) {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      `A-1,Case,300,200,150,12.5,48,${orientation},,${topOnly}\n`
    return parseOrderText(text, { unitSystem: 'metric' })
  }

  it('accepts "this side up" and "H" as upright only', () => {
    expect(rowWith('this side up', 'no').rows[0].allowedUpright).toEqual(['H'])
    expect(rowWith('H', 'no').rows[0].allowedUpright).toEqual(['H'])
  })

  it('accepts "any", "any side up" and "HWL" as all three uprights', () => {
    expect(rowWith('any', 'no').rows[0].allowedUpright).toEqual(['H', 'W', 'L'])
    expect(rowWith('any side up', 'no').rows[0].allowedUpright).toEqual(['H', 'W', 'L'])
    expect(rowWith('HWL', 'no').rows[0].allowedUpright).toEqual(['H', 'W', 'L'])
  })

  it('accepts a quoted "H,W" list and a space list "H W"', () => {
    expect(rowWith('"H,W"', 'no').rows[0].allowedUpright).toEqual(['H', 'W'])
    expect(rowWith('H W', 'no').rows[0].allowedUpright).toEqual(['H', 'W'])
  })

  it('defaults a blank orientation cell to H', () => {
    expect(rowWith('', 'no').rows[0].allowedUpright).toEqual(['H'])
  })

  it('reports an invalid orientation token', () => {
    const result = rowWith('sideways', 'no')
    expect(result.errors.some((e) => e.column === 'Orientation')).toBe(true)
  })

  it('accepts yes/no/true/false/1/0/y/n/x for top_only, defaulting blank to false', () => {
    expect(rowWith('H', 'yes').rows[0].topOnly).toBe(true)
    expect(rowWith('H', 'true').rows[0].topOnly).toBe(true)
    expect(rowWith('H', '1').rows[0].topOnly).toBe(true)
    expect(rowWith('H', 'y').rows[0].topOnly).toBe(true)
    expect(rowWith('H', 'x').rows[0].topOnly).toBe(true)
    expect(rowWith('H', 'no').rows[0].topOnly).toBe(false)
    expect(rowWith('H', 'false').rows[0].topOnly).toBe(false)
    expect(rowWith('H', '0').rows[0].topOnly).toBe(false)
    expect(rowWith('H', 'n').rows[0].topOnly).toBe(false)
    expect(rowWith('H', '').rows[0].topOnly).toBe(false)
  })
})

describe('field range validation', () => {
  it('rejects qty outside 1..20000 and non-integer qty', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,12.5,0,H,,no\n' +
      'A-2,Case,300,200,150,12.5,20001,H,,no\n' +
      'A-3,Case,300,200,150,12.5,1.5,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors.filter((e) => e.column === 'Qty')).toHaveLength(3)
  })

  it('rejects weight <= 0 and a missing required sku', () => {
    const text =
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
      'A-1,Case,300,200,150,0,48,H,,no\n' +
      ',Case,300,200,150,12.5,48,H,,no\n'
    const result = parseOrderText(text, { unitSystem: 'metric' })
    expect(result.errors.some((e) => e.row === 1 && e.column === 'Weight')).toBe(true)
    expect(result.errors.some((e) => e.row === 2 && e.column === 'SKU')).toBe(true)
  })
})

describe('empty input', () => {
  it('returns missing columns and no rows for empty text', () => {
    const result = parseOrderText('', { unitSystem: 'metric' })
    expect(result.rows).toEqual([])
    expect(result.missingColumns.length).toBeGreaterThan(0)
  })
})
