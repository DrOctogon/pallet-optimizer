/**
 * Long-search notice (task W8, controller ruling R11): the Case Designer's pallet search for
 * very small products can legitimately take ~11s to ~135s (it packs thousands of tiny case
 * shapes), so once a request has been in flight for more than 3s (see `useLongRunning`), this
 * shows a non-blocking, polite reassurance alongside the results/loading area instead of a
 * modal or a change to the existing spinner. It is deliberately separate from `CaseNotices`'s
 * four empty/no-fit states — those replace the results area on a settled response; this is
 * shown only while a request is genuinely still pending, and disappears the instant it
 * resolves, errors, or is superseded by new inputs (controller rules: no duplicate centre
 * banner, and the two inline inner-cap errors on the input panel are untouched by this).
 */
export function LongSearchNotice({ show }: { show: boolean }) {
  if (!show) return null
  return (
    <p className="case-notice case-long-search-notice" role="status" data-testid="case-long-search-notice">
      Large search — very small products can take a minute or two. You can keep editing; results update when it finishes.
    </p>
  )
}
