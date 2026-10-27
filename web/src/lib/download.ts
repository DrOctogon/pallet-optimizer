/**
 * Shared download trigger (task W6, seams §3.4): `TopBar.tsx` and `CaseActions.tsx` each
 * defined an identical `triggerDownload` helper — a temporary, invisible anchor clicked once
 * then removed — to kick off a browser download from a `blob:`/`data:` URL for PDF/PNG
 * exports. Extracted here so the mixed-pallet tool's own PDF/PNG/CSV exports (`MixedTool.tsx`,
 * `TopBar.tsx`'s mixed-mode actions) share the exact same implementation instead of a third
 * copy, with no behaviour change to either existing caller.
 */
export function triggerDownload(href: string, filename: string): void {
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
}
