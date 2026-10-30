import { useState } from 'react'
import type { CandidateV3 } from '../../lib/caseSchemaV3.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { useCarriers, useEstimate, useLanes, useParcelQuote } from '../../lib/shippingApi.ts'
import type {
  EstimateRequest,
  Lane,
  PackageIn,
  ParcelPackageIn,
  ProviderErrorOut,
  QuoteParcelRequest,
  QuoteParcelResult,
  SavedLane,
} from '../../lib/shippingSchema.ts'
import { isStale, useShippingStore } from '../../state/shippingStore.ts'
import type { LaneDraft } from '../../state/shippingStore.ts'
import type { QuoteFreightResult } from '../../lib/shippingSchema.ts'
import { stableKey } from '../../lib/stableKey.ts'
import { ApiError } from '../../lib/api.ts'
import { ParcelCheck } from './ParcelCheck.tsx'
import { LaneForm, shipDateWindow, validateLane } from './LaneForm.tsx'
import { RateTable } from './RateTable.tsx'
import { formatCents } from './QuoteHistory.tsx'

function buildEstimatePackage(candidate: CandidateV3): PackageIn {
  return {
    ref: candidate.candidate_key,
    length_mm: candidate.outside_mm.length,
    width_mm: candidate.outside_mm.width,
    height_mm: candidate.outside_mm.height,
    weight_kg: candidate.gross_weight_kg,
  }
}

function buildParcelPackage(candidate: CandidateV3): ParcelPackageIn {
  return { ...buildEstimatePackage(candidate), units_per_case: candidate.units_per_case }
}

function toLane(draft: LaneDraft): Lane {
  return {
    from_zip: draft.from_zip,
    to_zip: draft.to_zip,
    residential: draft.residential ?? false,
    ship_date: draft.ship_date ?? null,
    from_city: draft.from_city ?? null,
    from_state: draft.from_state ?? null,
    to_city: draft.to_city ?? null,
    to_state: draft.to_state ?? null,
  }
}

/** A fingerprint of everything that fed a quote (spec §1.4 "Stale"): the lane, hazmat flag
 * and exact packages sent. Two calls with the same inputs — even re-created objects — hash
 * to the same string, mirroring `useEstimate`'s own `stableKey` use. */
function fingerprintForRequest(lane: LaneDraft, hazmat: boolean, packages: ParcelPackageIn[]): string {
  return stableKey({ lane, hazmat, packages })
}

/** 429 `quotes_busy` arrives as an `ApiError` whose `message` is the raw wire code (spec
 * C7's `{"error": "quotes_busy"}`, surfaced verbatim by `shippingApi.ts`'s `throwIfNotOk`) —
 * this is where it's turned into the spec §1.4 sentence actually shown to the user. */
function friendlyMutationError(error: unknown): string {
  if (error instanceof ApiError && error.status === 429) {
    return 'Too many quote requests at once — try again in a moment.'
  }
  if (error instanceof Error) return error.message
  return 'Quote failed'
}

function formatQuotedAtTime(quotedAt: string): string {
  const d = new Date(quotedAt)
  return Number.isNaN(d.getTime()) ? quotedAt : d.toLocaleTimeString()
}

/** `results.case` is typed `QuoteParcelResult | QuoteFreightResult` (shared across every
 * tool, spec §7) but this panel only ever stores a `QuoteParcelResult` under the `case` key
 * (freight results live under `pallet`/`mixed`) — narrows via the one field that tells them
 * apart, `packages`, rather than casting. */
function isParcelResult(result: QuoteParcelResult | QuoteFreightResult): result is QuoteParcelResult {
  return 'packages' in result
}

/** One row per provider/package error (spec §1.4 "Partial", §4.3 "Hazmat"): a hazmat
 * refusal or a request-level `not_connected` has `provider: null`, so it renders as the
 * message alone rather than "null — hazmat_unsupported: ...". */
function ErrorRows({ errors }: { errors: ProviderErrorOut[] }) {
  if (errors.length === 0) return null
  return (
    <ul className="shipping-errors" data-testid="shipping-errors">
      {errors.map((e, i) => (
        <li key={`${e.provider ?? 'none'}-${e.code}-${i}`} data-testid={`shipping-error-${i}`}>
          {e.provider ? `${e.provider} — ${e.code}: ${e.message}` : e.message}
        </li>
      ))}
    </ul>
  )
}

/** The "Quote shipping for top 5" result's human label (task 15 follow-up; spec §1.2 doesn't
 * mandate a specific display, but the raw `candidate_key` — e.g.
 * "rsc|c|4000|2,2,4|0|208028x158800x416056|12|H" — isn't one): "Rank #<rank> ·
 * <outside LxWxH in the current unit system> · <units_per_case> units", built from the
 * candidate the panel already has in `topCandidates` (matched by `ref`/`candidate_key`).
 * Falls back to the raw `ref` when no candidate matches (e.g. a stored result from before a
 * re-sort dropped that candidate out of the current top 5). */
function top5RowLabel(ref: string, topCandidates: CandidateV3[], unitSystem: UnitSystem): string {
  const candidate = topCandidates.find((c) => c.candidate_key === ref)
  if (!candidate) return ref
  const { length, width, height } = candidate.outside_mm
  const dims =
    unitSystem === 'imperial'
      ? `${(length / 25.4).toFixed(2)} × ${(width / 25.4).toFixed(2)} × ${(height / 25.4).toFixed(2)} in`
      : `${length.toFixed(1)} × ${width.toFixed(1)} × ${height.toFixed(1)} mm`
  return `Rank #${candidate.rank} · ${dims} · ${candidate.units_per_case} units`
}

/** The "Quote shipping for top 5" result (spec §1.2 P-C1/P-M1): the quoted packages ranked
 * by cost per unit (lowest first), each showing its own cheapest service, with "Cheapest of
 * these 5" on the lowest. A package with no rates (`cheapest: null`, e.g. every provider
 * failed for it) is left out of the ranking entirely rather than sorted as if free. */
function Top5Results({ result, topCandidates, unitSystem }: { result: QuoteParcelResult; topCandidates: CandidateV3[]; unitSystem: UnitSystem }) {
  const ranked = result.packages
    .filter((pkg) => pkg.cheapest !== null)
    .map((pkg) => ({ pkg, line: pkg.lines[pkg.cheapest!.line_index]!, costPerUnitCents: pkg.cheapest!.cost_per_unit_cents }))
    .sort((a, b) => a.costPerUnitCents - b.costPerUnitCents)

  if (ranked.length === 0) return <p>No rates available for these cases.</p>

  const anyTest = ranked.some((r) => r.line.environment === 'test')

  return (
    <div className="shipping-top5-results" data-testid="shipping-top5-results">
      {anyTest && <p className="rate-table-test-header">Test rates are not real prices</p>}
      <ol>
        {ranked.map((r, i) => (
          <li key={r.pkg.ref} data-testid={`top5-row-${i}`}>
            <span className="top5-ref">{top5RowLabel(r.pkg.ref, topCandidates, unitSystem)}</span>
            <span className="top5-service">
              {r.line.carrier} {r.line.service_name}
            </span>
            <span className="top5-cost">{formatCents(r.costPerUnitCents)}/unit</span>
            {r.line.environment === 'test' && (
              <span className="test-badge">
                TEST<span className="visually-hidden"> rate (not a real price)</span>
              </span>
            )}
            {i === 0 && <span className="badge badge-success">Cheapest of these 5</span>}
          </li>
        ))}
      </ol>
    </div>
  )
}

export type ShippingPanelProps = {
  /** The currently selected candidate (undefined when none is selected yet). */
  candidate?: CandidateV3
  /** The candidate table's current top 5 rows, in its current sort order (spec §1.2 P-C1) —
   * supplied by `CaseAppBody` via `CandidateTable`'s `onVisibleChange` callback. Also used
   * to build a human label for each top-5 result row (task 15 follow-up) instead of the raw
   * `candidate_key`. */
  topCandidates: CandidateV3[]
  /** The candidate table's active-sort label for the "sorted by {active sort}" line. */
  sortLabel: string
  /** The app's current unit system, for the top-5 result label's outside dimensions
   * (task 15 follow-up). Defaults to 'imperial' when not supplied, matching the app's own
   * default (store.ts's `freshProjectState`). */
  unitSystem?: UnitSystem
}

/**
 * The case designer's shipping panel (spec §1.2, §1.4): a parcel check for the selected
 * candidate, a lane form, "Get parcel quotes" (quotes 1 case) and "Quote shipping for top 5"
 * (quotes the current top 5 rows), sharing one result slot per spec §7's shipping store
 * (`results.case`) — whichever button was pressed last decides whether the stored result
 * renders as a plain rate table (1 package) or the ranked top-5 list (>1 package).
 */
export function ShippingPanel({ candidate, topCandidates, sortLabel, unitSystem = 'imperial' }: ShippingPanelProps) {
  const laneDraft = useShippingStore((s) => s.lanes.case)
  const setLaneStore = useShippingStore((s) => s.setLane)
  const setResult = useShippingStore((s) => s.setResult)
  const resultEntry = useShippingStore((s) => s.results.case)
  const setCarriersOpen = useShippingStore((s) => s.setCarriersOpen)

  const [hazmat, setHazmat] = useState(false)
  const [mutationError, setMutationError] = useState<unknown>(null)
  const [quoting, setQuoting] = useState<'single' | 'top5' | null>(null)

  const lane: LaneDraft = laneDraft ?? { from_zip: '', to_zip: '', residential: false, ship_date: shipDateWindow().min }

  const carriers = useCarriers()
  const lanesHook = useLanes()
  const savedLanes: SavedLane[] = lanesHook.data ?? []

  const connectedParcelProviders = (carriers.data ?? []).filter((p) => p.modes.includes('parcel') && p.connected)
  const notConnected = carriers.data !== undefined && connectedParcelProviders.length === 0

  const estimateRequest: EstimateRequest | null = candidate
    ? { schema_version: 1, packages: [buildEstimatePackage(candidate)], handling_units: [] }
    : null
  const { data: estimateResult } = useEstimate(estimateRequest)
  const candidateEstimate = estimateResult?.packages[0]?.by_carrier

  const quoteMutation = useParcelQuote()

  const singlePackage = candidate ? buildParcelPackage(candidate) : null
  const top5Packages = topCandidates.slice(0, 5).map(buildParcelPackage)

  const laneValid = Object.keys(validateLane(lane)).length === 0

  const singleFingerprint = singlePackage ? fingerprintForRequest(lane, hazmat, [singlePackage]) : null
  const top5Fingerprint = top5Packages.length > 0 ? fingerprintForRequest(lane, hazmat, top5Packages) : null

  const parcelResult = resultEntry && isParcelResult(resultEntry.result) ? resultEntry.result : null
  const resultIsTop5 = parcelResult ? parcelResult.packages.length > 1 : false
  const currentFingerprint = parcelResult ? (resultIsTop5 ? top5Fingerprint : singleFingerprint) : null
  const stale = useShippingStore((s) => currentFingerprint !== null && isStale(s, 'case', currentFingerprint))

  async function runQuote(kind: 'single' | 'top5', packages: ParcelPackageIn[], fingerprint: string) {
    setMutationError(null)
    setQuoting(kind)
    const req: QuoteParcelRequest = { schema_version: 1, tool: 'case', lane: toLane(lane), packages, hazmat }
    try {
      const result = await quoteMutation.mutateAsync(req)
      setResult('case', result, fingerprint)
    } catch (e) {
      setMutationError(e)
    } finally {
      setQuoting(null)
    }
  }

  return (
    <section className="shipping-panel" data-testid="shipping-panel" aria-label="Shipping">
      <h2>Shipping</h2>

      {notConnected && (
        <div className="shipping-not-connected" role="status" data-testid="shipping-not-connected">
          <p>Not connected. Connect a parcel carrier to get quotes.</p>
          <button type="button" onClick={() => setCarriersOpen(true)}>
            Open Carriers
          </button>
        </div>
      )}

      {candidate && (
        <>
          <h3>Parcel check</h3>
          {candidateEstimate ? <ParcelCheck estimate={candidateEstimate} /> : <p>Loading parcel check…</p>}
        </>
      )}

      <h3>Quote this case</h3>
      <LaneForm
        lane={lane}
        onChange={(next) => setLaneStore('case', next)}
        hazmat={hazmat}
        onHazmatChange={setHazmat}
        savedLanes={savedLanes}
        onPickSavedLane={(saved) =>
          setLaneStore('case', { ...lane, from_zip: saved.from_zip, to_zip: saved.to_zip, residential: saved.residential })
        }
        onSaveLane={(input) => {
          void lanesHook.save(input)
        }}
      />

      <button
        type="button"
        onClick={() => singlePackage && singleFingerprint && void runQuote('single', [singlePackage], singleFingerprint)}
        disabled={!singlePackage || !laneValid || quoting !== null}
      >
        Get parcel quotes
      </button>

      <p className="shipping-top5-note">
        {`Quotes the 5 rows at the top of the table (sorted by ${sortLabel}). Re-sort, then quote again, to check others.`}
      </p>
      <button
        type="button"
        onClick={() => top5Packages.length > 0 && top5Fingerprint && void runQuote('top5', top5Packages, top5Fingerprint)}
        disabled={top5Packages.length === 0 || !laneValid || quoting !== null}
      >
        Quote shipping for top 5
      </button>

      {mutationError !== null && <p role="alert">{friendlyMutationError(mutationError)}</p>}

      {parcelResult && (
        <div className={stale ? 'shipping-result shipping-result-stale' : 'shipping-result'} data-testid="shipping-result">
          {stale && <p className="shipping-stale-note">Inputs changed — quote again</p>}
          <ErrorRows errors={parcelResult.errors} />
          {resultIsTop5 ? (
            <Top5Results result={parcelResult} topCandidates={topCandidates} unitSystem={unitSystem} />
          ) : (
            <RateTable lines={parcelResult.packages[0]?.lines ?? []} unitsPerCase={parcelResult.packages[0]?.units_per_case ?? 1} />
          )}
          <p className="shipping-footer">
            {`Quotes are estimates from your carrier accounts at ${formatQuotedAtTime(parcelResult.quoted_at)}. They exclude insurance, signature and other options not shown. Final charges are set by the carrier.`}
          </p>
        </div>
      )}
    </section>
  )
}
