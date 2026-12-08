import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useHistory, historyCsvUrl, getHistory } from '../../lib/shippingApi.ts'
import { quoteParcelResultSchema, quoteFreightResultSchema } from '../../lib/shippingSchema.ts'
import type { HistoryEntry, HistorySummary, RateLine } from '../../lib/shippingSchema.ts'

const HISTORY_LIMIT = 50

/** Integer-cents -> "$X,XXX.XX" (spec C8: never float for money; R30e: en-US thousands
 * grouping everywhere a dollar amount is shown). `cents` is always a whole number on the
 * wire, so plain integer division/remainder is exact — no float rounding bug to guard
 * against here (unlike a `(cents / 100).toFixed(2)` that would round the IEEE double
 * rather than the integer). `dollars` is already an integer by the time it reaches
 * `toLocaleString`, which only inserts separators — it never re-does the division, so the
 * "never a float for money" guarantee holds through the grouping too. */
export function formatCents(cents: number): string {
  const sign = cents < 0 ? '-' : ''
  const abs = Math.abs(cents)
  const dollars = Math.floor(abs / 100)
  const remainder = abs % 100
  return `${sign}$${dollars.toLocaleString('en-US')}.${String(remainder).padStart(2, '0')}`
}

/** A history entry's `response` is `Record<string, unknown>` on the wire (it's stored and
 * replayed opaquely) — re-parse it against the shape its own `kind` promises so the full
 * lines table has typed `RateLine`s instead of reaching into `unknown` by hand. Returns
 * `[]` (never throws) for a response that doesn't parse, so a corrupt/older row still
 * expands without crashing the dialog. */
function linesFromEntry(entry: HistoryEntry): RateLine[] {
  if (entry.kind === 'parcel') {
    const parsed = quoteParcelResultSchema.safeParse(entry.response)
    return parsed.success ? parsed.data.packages.flatMap((p) => p.lines) : []
  }
  const parsed = quoteFreightResultSchema.safeParse(entry.response)
  if (!parsed.success) return []
  return [...parsed.data.ltl, ...parsed.data.ftl, ...(parsed.data.parcel?.lines ?? [])]
}

function ExpandedEntry({ id }: { id: string }) {
  const { data: entry, isLoading, error } = useQuery({ queryKey: ['quote-history-entry', id], queryFn: () => getHistory(id) })

  if (isLoading) return <p>Loading…</p>
  if (error) return <p role="alert">{error instanceof Error ? error.message : 'Failed to load'}</p>
  if (!entry) return null

  const lines = linesFromEntry(entry)
  if (lines.length === 0) return <p>No rate lines.</p>

  return (
    <table className="quote-history-lines">
      <thead>
        <tr>
          <th scope="col">Provider</th>
          <th scope="col">Carrier</th>
          <th scope="col">Service</th>
          <th scope="col">Amount</th>
          <th scope="col">Transit days</th>
          <th scope="col">Environment</th>
          <th scope="col">Basis</th>
        </tr>
      </thead>
      <tbody>
        {lines.map((line, i) => (
          <tr key={`${line.provider}-${line.service_code}-${i}`}>
            <td>{line.provider}</td>
            <td>{line.carrier}</td>
            <td>{line.service_name}</td>
            <td>
              {formatCents(line.amount_cents)}
              {line.environment === 'test' && (
                <span className="test-badge">
                  TEST<span className="visually-hidden"> rate (not a real price)</span>
                </span>
              )}
            </td>
            <td>{line.transit_days ?? '—'}</td>
            <td>{line.environment}</td>
            <td>{line.basis}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function HistoryRow({ item, expanded, onToggle }: { item: HistorySummary; expanded: boolean; onToggle: () => void }) {
  return (
    <li className="quote-history-row">
      <button type="button" onClick={onToggle} aria-expanded={expanded}>
        <span>{item.created_at}</span>
        <span>{item.tool}</span>
        <span>
          {item.from_zip} → {item.to_zip}
        </span>
        <span>{item.cheapest_cents !== null ? formatCents(item.cheapest_cents) : '—'}</span>
        <span>{item.providers.join(', ')}</span>
      </button>
      {expanded && <ExpandedEntry id={item.id} />}
    </li>
  )
}

/**
 * Quote history tab (spec §1.5): the last 500 quotes via `useHistory`, each expandable to
 * its full rate lines, with "Export CSV" (a plain download link, never a fetch call) and
 * "Clear history" (with an inline confirm, same pattern as the Carriers dialog's
 * Disconnect). Rendered inside `CarriersDialog`'s History tab.
 */
export function QuoteHistory() {
  const { data, isLoading, error, clear } = useHistory(HISTORY_LIMIT, 0)
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [confirmingClear, setConfirmingClear] = useState(false)

  async function confirmClear() {
    await clear()
    setConfirmingClear(false)
    setExpandedId(null)
  }

  const items = data?.items ?? []

  return (
    <div className="quote-history">
      {error && <p role="alert">{error.message}</p>}
      {!error && isLoading && <p>Loading…</p>}

      <div className="quote-history-toolbar">
        <a href={historyCsvUrl()} download>
          Export CSV
        </a>
        {!confirmingClear && (
          <button type="button" onClick={() => setConfirmingClear(true)} disabled={items.length === 0}>
            Clear history
          </button>
        )}
        {confirmingClear && (
          <>
            <span>Clear all quote history?</span>
            <button type="button" onClick={confirmClear}>
              Confirm clear
            </button>
            <button type="button" onClick={() => setConfirmingClear(false)}>
              Cancel
            </button>
          </>
        )}
      </div>

      {data && items.length === 0 && <p>No quotes yet.</p>}

      {items.length > 0 && (
        <ul className="quote-history-list">
          {items.map((item) => (
            <HistoryRow
              key={item.id}
              item={item}
              expanded={expandedId === item.id}
              onToggle={() => setExpandedId((prev) => (prev === item.id ? null : item.id))}
            />
          ))}
        </ul>
      )}
    </div>
  )
}
