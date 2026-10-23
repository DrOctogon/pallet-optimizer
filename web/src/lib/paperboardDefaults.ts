import type { InnerSpec, PaperBoard } from './caseSchemaV3.ts'

/** The §4.2 paperboard table defaults: calipers whole-µm mm, SBS grammage rule `gsm ≈ 22 × pt`. */
export const PAPERBOARDS: PaperBoard[] = [
  { key: 'sbs-16', name: 'SBS 16 pt', caliper_mm: 0.406, grammage_gsm: 352, derived: false },
  { key: 'sbs-18', name: 'SBS 18 pt', caliper_mm: 0.457, grammage_gsm: 396, derived: false },
  { key: 'sbs-24', name: 'SBS 24 pt', caliper_mm: 0.61, grammage_gsm: 528, derived: false },
  { key: 'fbb-18', name: 'Folding boxboard 18 pt', caliper_mm: 0.457, grammage_gsm: 396, derived: true },
  { key: 'ccnb-20', name: 'Recycled CCNB 20 pt', caliper_mm: 0.508, grammage_gsm: 440, derived: true },
]

/** Inner-carton closing styles (§4.1), each with a short, one-line explanation for the picker UI. */
export const INNER_STYLES: { key: InnerSpec['style']; label: string; description: string }[] = [
  { key: 'rte', label: 'Reverse tuck end', description: 'The top and bottom tucks fold in from opposite panels.' },
  { key: 'ste', label: 'Straight tuck end', description: 'The top and bottom flaps hinge from the same panel and tuck the same way.' },
  { key: 'seal_end', label: 'Seal end', description: 'Both ends are full-overlap flaps that are glued shut, with no tucks.' },
  { key: 'auto_bottom', label: 'Auto-bottom (crash lock)', description: 'A crash-lock bottom pops flat to close, with a reverse tuck top.' },
]

const SBS_18 = PAPERBOARDS[1]! // 'sbs-18', spec §4.2 default board

/** New-inner-carton default: RTE on SBS 18 pt, Designed sizing with units per inner `[6]`. */
export function newInnerSpec(): InnerSpec {
  return {
    style: 'rte',
    board: SBS_18,
    blank: { glue_mm: 15, tuck_mm: 15 },
    clearance_mm: { length: 1, width: 1, height: 1 },
    allowed_upright: ['H', 'W', 'L'],
    sizing: { kind: 'designed', units_per_inner: [6] },
  }
}
