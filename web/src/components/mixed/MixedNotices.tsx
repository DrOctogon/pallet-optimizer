import type { ApiError } from '../../lib/api.ts'

/** FastAPI's pydantic validation-error shape (mirrors `CaseNotices.tsx`'s `isSizingTooLargeError`). */
type DetailEntry = { loc?: unknown[]; msg?: string }

/** pydantic prefixes custom validator messages with "Value error, " (mirrors `api.ts`'s
 * `firstDetailMessage`); stripped here too since this reads `body.detail` directly rather than
 * through `error.message` (which only ever carries the *first* detail entry's text). */
function stripValueErrorPrefix(msg: string): string {
  return msg.replace(/^Value error,\s*/, '')
}

/** The detail entries for the over-cap 422 (spec §4.4, controller: "custom limit errors at
 * `[\"body\",\"skus\"]`") — `loc` ends in `"skus"`, per R5's three sentences (SKU count, case
 * count, pallet-count/"build the rest as a second order"). There may be more than one if
 * several caps fail at once. */
function skusLocMessages(error: ApiError): string[] {
  const body = error.body as { detail?: DetailEntry[] } | null
  if (!body?.detail) return []
  return body.detail
    .filter((d) => Array.isArray(d.loc) && d.loc[d.loc.length - 1] === 'skus' && typeof d.msg === 'string')
    .map((d) => stripValueErrorPrefix(d.msg!))
}

export type MixedNoticesProps = { error: ApiError | null }

/**
 * The mixed-pallet tool's notices (task W5, spec §8.1/§9.1, criterion 12): the over-cap 422
 * sentences shown above/under the grid, driven by the hook's error at `["body","skus"]"; any
 * other error falls back to the generic "Couldn't calculate" banner (`Notices.tsx`'s pattern).
 */
export function MixedNotices({ error }: MixedNoticesProps) {
  if (!error) return null

  if (error.status === 422) {
    const messages = skusLocMessages(error)
    if (messages.length > 0) {
      return (
        <div className="mixed-notices" data-testid="mixed-notices-over-cap">
          {messages.map((msg, i) => (
            <p key={i} role="alert">
              {msg}
            </p>
          ))}
        </div>
      )
    }
  }

  return (
    <div className="mixed-notices">
      <p role="alert">Couldn&apos;t calculate: {error.message}</p>
    </div>
  )
}
