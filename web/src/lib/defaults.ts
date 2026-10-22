import type { Inputs, UnitSystem } from './schema.ts'

/** Minimal pallet shape shared by presets, custom pallets and starter inputs. */
export type PalletLike = {
  name: string
  length_mm: number
  width_mm: number
  height_mm: number
  weight_kg: number
}

export const PRESET_KEYS_DEFAULT: Record<UnitSystem, string> = {
  imperial: 'gma-48x40',
  metric: 'eur-1',
}

/** Used only when `/api/pallets` fails; matches the GMA and EUR-1 rows of spec §4.4. */
export const FALLBACK_PALLETS: PalletLike[] = [
  { name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 },
  { name: 'EUR 1 (EPAL) 1200×800', length_mm: 1200, width_mm: 800, height_mm: 144, weight_kg: 25.0 },
]

/** New-project defaults (§4.5): starter case pre-filled in both unit systems. */
export function starterInputs(u: UnitSystem, pallet: PalletLike): Inputs {
  return {
    schema_version: 1,
    mode: 'single_sku_case',
    case: {
      id: crypto.randomUUID(),
      length_mm: 406.4,
      width_mm: 304.8,
      height_mm: 254,
      weight_kg: 9.97903214,
      allowed_upright: ['H'],
    },
    pallet: {
      name: pallet.name,
      length_mm: pallet.length_mm,
      width_mm: pallet.width_mm,
      height_mm: pallet.height_mm,
      weight_kg: pallet.weight_kg,
    },
    constraints: {
      max_load_height_mm: u === 'imperial' ? 1524 : 1500,
      max_gross_weight_kg: u === 'imperial' ? 997.9032 : 1000,
      max_overhang_mm: { length: 0, width: 0 },
      max_underhang_mm: { length: null, width: null },
      max_layers: null,
    },
  }
}
