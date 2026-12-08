import type { ByCarrier, Flag } from '../../lib/shippingSchema.ts'

// Case designer parcel flags (spec §1.2, §2.2): compact badges for the candidate table's
// "Parcel flags" column, plus the per-flag sentences ParcelCheck lists out in full. A `Flag`
// on the wire is per-carrier (`estimate.fedex.flags`, `estimate.ups.flags`, `estimate.usps.flags`),
// but the spec's badge list (`AH`, `Large`, `Over max`, `USPS nonstd`, `USPS oversize`,
// `USPS over max`, `usps_dim_capped` -> "USPS DIM cap") is carrier-agnostic, so this module
// flattens all three carriers' flags and groups by `code` (not `sub`): the same code raised by
// two carriers (e.g. FedEx and UPS both flagging `AH`) becomes one badge with both carriers'
// rule text in its tooltip, rather than two near-identical badges.

const CARRIER_ORDER = ['fedex', 'ups', 'usps'] as const
type CarrierKey = (typeof CARRIER_ORDER)[number]
const CARRIER_LABEL: Record<CarrierKey, string> = { fedex: 'FedEx', ups: 'UPS', usps: 'USPS' }

/** Spec §1.2's display label for each flag code; `usps_dim_capped` is the one renamed
 * ("USPS DIM cap") — every other code's wire spelling is already the display label. */
const DISPLAY_LABEL: Record<string, string> = {
  usps_dim_capped: 'USPS DIM cap',
}

function displayLabel(code: string): string {
  return DISPLAY_LABEL[code] ?? code
}

export type FlagBadge = { code: string; label: string; title: string; srText: string }

/** One badge per distinct flag `code` across all three carriers (spec §1.2: "compact
 * badges, each with a tooltip naming the rule"), carrying every carrier's rule text that
 * raised it. Order follows first-seen code across fedex, then ups, then usps, so badge
 * order is stable for a given estimate. */
export function collectFlagBadges(estimate: ByCarrier): FlagBadge[] {
  const order: string[] = []
  const textsByCode = new Map<string, string[]>()
  for (const carrier of CARRIER_ORDER) {
    for (const flag of estimate[carrier].flags) {
      const line = `${CARRIER_LABEL[carrier]}: ${flag.text}`
      const existing = textsByCode.get(flag.code)
      if (!existing) {
        order.push(flag.code)
        textsByCode.set(flag.code, [line])
      } else if (!existing.includes(line)) {
        existing.push(line)
      }
    }
  }
  return order.map((code) => {
    const label = displayLabel(code)
    const title = textsByCode.get(code)!.join('; ')
    return { code, label, title, srText: `${label} flag: ${title}` }
  })
}

/** One sentence per flag instance (not deduped across carriers, and not grouped by code,
 * unlike `collectFlagBadges`): ParcelCheck (spec §1.2 "each flag explained in a sentence")
 * wants every carrier's own wording, including repeated USPS nonstd sub-flags. */
export function collectFlagSentences(estimate: ByCarrier): string[] {
  const sentences: string[] = []
  for (const carrier of CARRIER_ORDER) {
    for (const flag of estimate[carrier].flags as Flag[]) {
      sentences.push(`${CARRIER_LABEL[carrier]} ${displayLabel(flag.code)}: ${flag.text}.`)
    }
  }
  return sentences
}

/**
 * The candidate table's "Parcel flags" cell (spec §1.2): compact badges, each with a
 * `title` tooltip naming the rule and an sr-only text equivalent (spec §7 "Accessibility").
 * Renders "—" when the candidate has no flags on any carrier.
 */
export function ParcelFlags({ estimate }: { estimate: ByCarrier }) {
  const badges = collectFlagBadges(estimate)
  if (badges.length === 0) {
    return <span className="parcel-flags-none">—</span>
  }
  return (
    <span className="parcel-flags">
      {badges.map((b) => (
        <span key={b.code} className="badge badge-flag" title={b.title}>
          {b.label}
          <span className="visually-hidden">{b.srText}</span>
        </span>
      ))}
    </span>
  )
}
