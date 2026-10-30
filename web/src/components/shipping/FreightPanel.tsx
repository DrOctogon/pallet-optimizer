import { useState } from 'react'
import { useAppStore } from '../../state/store.ts'
import { useCarriers, useEstimate, useFreightQuote, useLanes } from '../../lib/shippingApi.ts'
import type {
  EstimateRequest,
  FreightHandlingUnitIn,
  FreightLane,
  OrderParcelPackageIn,
  PackageIn,
  ProviderErrorOut,
  QuoteFreightRequest,
  QuoteFreightResult,
  SavedLane,
} from '../../lib/shippingSchema.ts'
import { isStale, useShippingStore } from '../../state/shippingStore.ts'
import type { LaneDraft } from '../../state/shippingStore.ts'
import { stableKey } from '../../lib/stableKey.ts'
import { ApiError } from '../../lib/api.ts'
import { parcelAvailability } from '../../lib/freightUnits.ts'
import { LaneForm, shipDateWindow, validateLane } from './LaneForm.tsx'
import { RateTable } from './RateTable.tsx'
import { HandlingUnitTable } from './HandlingUnitTable.tsx'
import { CompareModes } from './CompareModes.tsx'

const KG_PER_LB = 0.45359237
const FTL_SUGGEST_PALLETS = 6
const FTL_SUGGEST_LB = 10_000

function lb(kg: number): number {
  return kg / KG_PER_LB
}

function toFreightLane(draft: LaneDraft): FreightLane {
  return {
    from_zip: draft.from_zip,
    to_zip: draft.to_zip,
    pickup_date: draft.pickup_date ?? '',
    accessorials: draft.accessorials ?? [],
  }
}

/** 429 `quotes_busy` (spec §1.4), mirroring `ShippingPanel.tsx`'s own `friendlyMutationError`. */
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

/** R29 (T15 concern): what was actually sent on the last successful quote in *this*
 * mount — the modes requested and the parcel packages included, as opposed to the live
 * `ftlRequested`/`parcelForRequest` values the form would send on the *next* click. Set
 * once in `runQuote`'s success path; read by the result section so unticking "Also quote
 * truckload" (or any other input change) after a quote never silently hides a section
 * that was genuinely quoted — the fingerprint/stale mechanism already covers "inputs
 * changed since this quote" without the visibility itself needing to track the live form. */
type AsQuoted = { modes: ('ltl' | 'ftl')[]; parcelPackages: OrderParcelPackageIn[] | null }

/** Best-effort recovery for a result that was already sitting in the shipping store when
 * this panel mounted (e.g. switching tools away and back) — before any quote has run in
 * *this* mount there's no `AsQuoted` yet, so infer it from the result's own shape: FTL was
 * requested if its lines came back non-empty, or if there's an FTL-mode error on record
 * (a gated/failed FTL call still proves FTL was asked for). This only matters until the
 * next quote in this session sets the real `AsQuoted` from the actual request. */
function inferModesFromResult(result: QuoteFreightResult): ('ltl' | 'ftl')[] {
  const ftlRequested = result.ftl.length > 0 || result.errors.some((e) => e.mode === 'ftl')
  return ftlRequested ? ['ltl', 'ftl'] : ['ltl']
}

/** One row per provider/mode error (spec §1.4 "Partial", §4.3 "Hazmat"/"not_connected") —
 * mirrors `ShippingPanel.tsx`'s own `ErrorRows`. R30b: `provider_not_available` rows are
 * filtered out by the caller before they reach here — that information is already shown
 * as the neutral gated-provider placeholder (`gates[mode]`, spec §3.1a's exact wording)
 * right above the empty LTL/Truckload table, so showing it a second time as a red error
 * bullet duplicated it with alarming styling for a state that isn't actually an error. */
function ErrorRows({ errors }: { errors: ProviderErrorOut[] }) {
  if (errors.length === 0) return null
  return (
    <ul className="shipping-errors" data-testid="freight-errors">
      {errors.map((e, i) => (
        <li key={`${e.provider ?? 'none'}-${e.code}-${i}`} data-testid={`freight-error-${i}`}>
          {e.provider ? `${e.provider} — ${e.code}: ${e.message}` : e.message}
        </li>
      ))}
    </ul>
  )
}

export type FreightPanelProps = {
  /** Which tool mounted this panel (spec §1.3): decides the shipping-store slot
   * (`lanes.pallet`/`results.pallet` or `lanes.mixed`/`results.mixed`) and the `tool` field
   * sent on the quote request. */
  tool: 'pallet' | 'mixed'
  /** One handling-unit line per the caller's own builder (`lib/freightUnits.ts`): the Pallet
   * tool sends one line (the selected solution x the pallet-count input), the Mixed tool
   * sends one line per build x copies. */
  handlingUnits: FreightHandlingUnitIn[]
  /** Parcel-mode candidate packages (spec §1.3), already built by the caller
   * (`lib/freightUnits.ts`'s `palletParcelPackages`/`mixedParcelPackages`). `null`/`undefined`
   * means parcel mode doesn't apply to this order at all (no candidate packages to check). */
  parcelPackages?: OrderParcelPackageIn[] | null
  /** Total product/case units for the compare strip's per-unit basis and the parcel
   * "N x single-case rate" count (spec §4.3 `total_units`). */
  totalUnits?: number | null
}

/**
 * The Pallet/Mixed freight panel (spec §1.3, §1.4): handling units + shipment summary
 * (estimate, fetched automatically — estimates are free, spec C3), a freight lane form,
 * "Get freight quotes" (LTL always, FTL only over the §2.3 thresholds or "Also quote
 * truckload"), the LTL/Truckload result tables (gated-provider placeholders verbatim, spec
 * §3.1a), a parcel-mode section when available, and the "Compare modes" strip.
 */
export function FreightPanel({ tool, handlingUnits, parcelPackages, totalUnits }: FreightPanelProps) {
  const unitSystem = useAppStore((s) => s.unitSystem)

  const laneDraft = useShippingStore((s) => s.lanes[tool])
  const setLaneStore = useShippingStore((s) => s.setLane)
  const setResult = useShippingStore((s) => s.setResult)
  const resultEntry = useShippingStore((s) => s.results[tool])
  const setCarriersOpen = useShippingStore((s) => s.setCarriersOpen)

  const [hazmat, setHazmat] = useState(false)
  const [alsoQuoteTruckload, setAlsoQuoteTruckload] = useState(false)
  const [stackable, setStackable] = useState<Record<string, boolean>>({})
  const [mutationError, setMutationError] = useState<unknown>(null)
  const [quoting, setQuoting] = useState(false)

  const lane: LaneDraft = laneDraft ?? { from_zip: '', to_zip: '', pickup_date: shipDateWindow().min, accessorials: [] }

  const carriers = useCarriers()
  const lanesHook = useLanes()
  const savedLanes: SavedLane[] = lanesHook.data ?? []

  const ltlConnected = (carriers.data ?? []).some((p) => p.modes.includes('ltl') && p.connected)
  const ftlConnected = (carriers.data ?? []).some((p) => p.modes.includes('ftl') && p.connected)
  const notConnected = carriers.data !== undefined && !ltlConnected && !ftlConnected

  const mergedHandlingUnits: FreightHandlingUnitIn[] = handlingUnits.map((hu) => ({
    ...hu,
    stackable: stackable[hu.ref] ?? hu.stackable,
  }))

  const estimateRequest: EstimateRequest | null =
    mergedHandlingUnits.length > 0 ? { schema_version: 1, packages: [], handling_units: mergedHandlingUnits } : null
  const { data: estimateResult } = useEstimate(estimateRequest)

  // Parcel mode's own package-level estimate (spec §1.3 "every case passes the parcel
  // limits"): a second, independent `/api/shipping/estimate` call so a flagged case can be
  // caught even when the caller didn't already check it (mirrors the case designer's own
  // per-candidate estimate call, `CandidateTable.tsx`).
  const hasParcelCandidate = (parcelPackages?.length ?? 0) > 0
  const packageEstimateRequest: EstimateRequest | null = hasParcelCandidate
    ? {
        schema_version: 1,
        packages: (parcelPackages ?? []).map(
          (p): PackageIn => ({ ref: p.ref, length_mm: p.length_mm, width_mm: p.width_mm, height_mm: p.height_mm, weight_kg: p.weight_kg }),
        ),
        handling_units: [],
      }
    : null
  const { data: packageEstimateResult } = useEstimate(packageEstimateRequest)
  const estimatesByRef = packageEstimateResult
    ? Object.fromEntries(packageEstimateResult.packages.map((p) => [p.ref, p.by_carrier]))
    : undefined
  const parcelCheck = parcelPackages !== undefined && parcelPackages !== null ? parcelAvailability(parcelPackages, estimatesByRef) : null

  const totalPallets = mergedHandlingUnits.reduce((sum, hu) => sum + hu.count, 0)
  const totalWeightLb = mergedHandlingUnits.reduce((sum, hu) => sum + hu.count * lb(hu.weight_kg), 0)
  const ftlRequested = totalPallets >= FTL_SUGGEST_PALLETS || totalWeightLb >= FTL_SUGGEST_LB || alsoQuoteTruckload
  const modes: ('ltl' | 'ftl')[] = ftlRequested ? ['ltl', 'ftl'] : ['ltl']

  const laneValid = Object.keys(validateLane(lane, undefined, 'freight')).length === 0
  const canQuote = laneValid && mergedHandlingUnits.length > 0

  const quoteMutation = useFreightQuote()

  const freightResult = resultEntry && 'ltl' in resultEntry.result ? (resultEntry.result as QuoteFreightResult) : null

  // R29 (T15 concern): the modes/parcel_packages actually sent on the last successful
  // quote in this mount, falling back to inferring from a result already in the store
  // (e.g. this panel just remounted after a tool switch) when no quote has run here yet.
  const [asQuoted, setAsQuoted] = useState<AsQuoted | null>(null)
  const renderedModes = asQuoted?.modes ?? (freightResult ? inferModesFromResult(freightResult) : modes)
  const showFtlSection = renderedModes.includes('ftl')
  const asQuotedParcelPackages = asQuoted?.parcelPackages ?? null
  // R30a: per-SKU divisor for the Parcel table's "cost per unit" column — each line there
  // is a whole-SKU scaled total (single-case rate x count), not a single-unit rate, so the
  // divisor has to be *that SKU's* `count x units_per_case`, keyed by its own `ref`/
  // `package_ref`, not the shipment-wide `costUnitsDivisor` used for LTL/Truckload.
  const parcelDivisors: Record<string, number> | undefined = asQuotedParcelPackages
    ? Object.fromEntries(asQuotedParcelPackages.map((p) => [p.ref, p.count * p.units_per_case]))
    : undefined

  const parcelForRequest = parcelCheck?.available ? (parcelPackages ?? null) : null
  const fingerprint = stableKey({ tool, lane, hazmat, handlingUnits: mergedHandlingUnits, modes, parcelPackages: parcelForRequest, totalUnits })
  const stale = useShippingStore((s) => freightResult !== null && isStale(s, tool, fingerprint))

  async function runQuote() {
    setMutationError(null)
    setQuoting(true)
    const req: QuoteFreightRequest = {
      schema_version: 1,
      tool,
      hazmat,
      lane: toFreightLane(lane),
      handling_units: mergedHandlingUnits,
      modes,
      total_units: totalUnits ?? null,
      parcel_packages: parcelForRequest,
      providers: null,
    }
    try {
      const result = await quoteMutation.mutateAsync(req)
      setResult(tool, result, fingerprint)
      setAsQuoted({ modes, parcelPackages: parcelForRequest })
    } catch (e) {
      setMutationError(e)
    } finally {
      setQuoting(false)
    }
  }

  const ltlGateText = (carriers.data ?? []).find((p) => p.modes.includes('ltl') && p.gates.ltl)?.gates.ltl ?? null
  const ftlGateText = (carriers.data ?? []).find((p) => p.modes.includes('ftl') && p.gates.ftl)?.gates.ftl ?? null
  const costUnitsDivisor = totalUnits ?? (totalPallets > 0 ? totalPallets : 1)

  return (
    <section className="freight-panel" data-testid="freight-panel" aria-label="Freight">
      <h2>Freight</h2>

      {notConnected && (
        <div className="shipping-not-connected" role="status" data-testid="freight-not-connected">
          <p>Not connected. Connect an LTL or truckload carrier to get quotes.</p>
          <button type="button" onClick={() => setCarriersOpen(true)}>
            Open Carriers
          </button>
        </div>
      )}

      <h3>Handling units</h3>
      <HandlingUnitTable
        units={estimateResult?.handling_units ?? []}
        shipment={estimateResult?.shipment ?? null}
        unitSystem={unitSystem}
        stackable={stackable}
        onStackableChange={(ref, v) => setStackable((prev) => ({ ...prev, [ref]: v }))}
      />
      {estimateResult?.shipment?.ftl_suggested && <p className="freight-ftl-suggestion">Truckload may be cheaper</p>}

      {hasParcelCandidate && parcelCheck && !parcelCheck.available && (
        <p className="freight-parcel-unavailable" data-testid="freight-parcel-unavailable">
          {`Parcel: not available for this order (${parcelCheck.reason}).`}
        </p>
      )}

      <h3>Get freight quotes</h3>
      <LaneForm
        variant="freight"
        lane={lane}
        onChange={(next) => setLaneStore(tool, next)}
        hazmat={hazmat}
        onHazmatChange={setHazmat}
        savedLanes={savedLanes}
        onPickSavedLane={(saved) => setLaneStore(tool, { ...lane, from_zip: saved.from_zip, to_zip: saved.to_zip, accessorials: saved.accessorials })}
        onSaveLane={(input) => {
          void lanesHook.save(input)
        }}
      />

      <label className="field-checkbox">
        <input type="checkbox" checked={alsoQuoteTruckload} onChange={(e) => setAlsoQuoteTruckload(e.target.checked)} />
        Also quote truckload
      </label>

      <button type="button" onClick={() => void runQuote()} disabled={!canQuote || quoting}>
        Get freight quotes
      </button>

      {mutationError !== null && <p role="alert">{friendlyMutationError(mutationError)}</p>}

      {freightResult && (
        <div className={stale ? 'shipping-result shipping-result-stale' : 'shipping-result'} data-testid="freight-result">
          {stale && <p className="shipping-stale-note">Inputs changed — quote again</p>}
          <ErrorRows errors={freightResult.errors.filter((e) => e.code !== 'provider_not_available')} />

          <h3>LTL</h3>
          {freightResult.ltl.length > 0 ? (
            <RateTable lines={freightResult.ltl} unitsPerCase={costUnitsDivisor} showQuoteMeta />
          ) : ltlGateText ? (
            <p>{ltlGateText}</p>
          ) : (
            <p>No LTL rates returned.</p>
          )}

          {showFtlSection && (
            <>
              <h3>Truckload</h3>
              {freightResult.ftl.length > 0 ? (
                <RateTable lines={freightResult.ftl} unitsPerCase={costUnitsDivisor} showQuoteMeta />
              ) : ftlGateText ? (
                <p>{ftlGateText}</p>
              ) : (
                <p>No truckload rates returned.</p>
              )}
            </>
          )}

          {freightResult.parcel && (
            <>
              <h3>Parcel</h3>
              <RateTable
                lines={freightResult.parcel.lines}
                unitsPerCase={1}
                unitsPerCaseByRef={parcelDivisors}
                caption={freightResult.parcel.count_note}
              />
            </>
          )}

          <CompareModes entries={freightResult.compare} totalUnits={totalUnits} />

          <p className="shipping-footer">
            {`Quotes are estimates from your carrier accounts at ${formatQuotedAtTime(freightResult.quoted_at)}. They exclude insurance, signature and other options not shown. Final charges are set by the carrier.`}
          </p>
        </div>
      )}
    </section>
  )
}
