import { expect, test } from '@playwright/test'
import type { BrowserContext, ConsoleMessage, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

// Same port-override escape hatch as slice1.spec.ts/phase2.spec.ts (see slice1's header
// comment for the full rationale): only exercised when a local port is busy, never changes
// the committed default.
const API_PORT = process.env.PALLETOPT_E2E_API_PORT ?? '8765'

function wireConsoleCapture(p: Page, consoleErrors: string[], pageErrors: string[]) {
  p.on('console', (msg: ConsoleMessage) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text())
  })
  p.on('pageerror', (err: Error) => pageErrors.push(String(err)))
}

async function rerouteApiIfNeeded(context: BrowserContext) {
  if (API_PORT === '8765') return
  await context.route('**/api/**', (route) => {
    const url = new URL(route.request().url())
    url.port = API_PORT
    void route.continue({ url: url.toString() })
  })
}

/** Counts real PDF page objects (`/Type /Page`, excluding the `/Pages` tree node) by
 * scanning the raw bytes as latin1 text. Page/object dictionaries in a classic
 * (non-xref-stream) PDF — which is what reportlab's `canvas.Canvas` produces here — are
 * written as plain ASCII, never inside a compressed content stream, so this needs no
 * FlateDecode inflation to be a reliable, deterministic signal of how many pages a PDF
 * has (report_case.py: 2 pages without `vehicle_load`, 3 with it — the third being the
 * vehicle page this asserts on, criterion 11 "PDF contains the vehicle page").
 */
function countPdfPages(bytes: Buffer): number {
  const text = bytes.toString('latin1')
  const matches = text.match(/\/Type\s*\/Page(?!s)\b/g)
  return matches ? matches.length : 0
}

test('Case Designer inner carton + vehicle end-to-end flow (criterion 11)', async ({ page, context }, testInfo) => {
  // This spec's multi-stage share-round-trip chains (decode -> design -> pallet-solve ->
  // vehicle-load, each its own 300ms-debounced request) run noticeably slower when Playwright
  // runs this file's tests concurrently with slice1/phase2 against the one single-worker
  // uvicorn dev server (`make e2e`'s default worker count) than in isolation; `test.slow()`
  // triples the default 30s test timeout so a real pass isn't flagged as a timeout under that
  // contention instead of papering over it by shortening the flow.
  testInfo.setTimeout(testInfo.timeout * 3)
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  await page.goto('/')
  const origin = new URL(page.url()).origin
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })

  // --- Case design, product defaults (criterion 1's worked example, already the Case
  // Designer's default: 100 × 50 × 200 mm, 0.5 kg) ------------------------------------------
  await page.getByRole('button', { name: 'Case design' }).click()

  // --- Turn on Inner carton; Designed sizing is the default (units per inner 6); set
  // inners per case to 4 (brief: "units per inner 6 and inners per case 4") -----------------
  const innerSection = page.getByTestId('case-inner-section')
  await innerSection.getByRole('switch', { name: 'Use an inner carton' }).click()
  await expect(page.getByRole('tab', { name: 'Designed inner', exact: true })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByLabel('Units per inner')).toHaveValue('6')

  const designResponse = page.waitForResponse((res) => res.url().includes('/api/case-design') && res.request().method() === 'POST' && res.status() === 200)
  await page.getByTestId('sizing-search').getByLabel('Inners per case').fill('4')
  await designResponse

  // --- Results show units/inner and inner size; select the top row -------------------------
  const table = page.getByTestId('candidate-table')
  await expect(table).toBeVisible()
  const topRow = table.locator('tbody tr').first()
  await expect(topRow.getByTestId('cell-units_per_inner')).not.toHaveText('—')
  await expect(topRow.getByTestId('cell-inner_size')).not.toHaveText('—')
  await topRow.click()
  await expect(topRow).toHaveAttribute('aria-selected', 'true')

  // --- In case shows inners with products (the default view) -------------------------------
  await expect(page.getByRole('group', { name: 'Case view' }).getByRole('button', { name: 'In case' })).toHaveAttribute('aria-pressed', 'true')
  const caseCanvas = page.locator('#case-viewer3d-canvas canvas')
  await expect(caseCanvas).toBeVisible()

  // --- On vehicle -> pick 40' container -> summary shows pallets/units per vehicle ----------
  await page.getByRole('group', { name: 'Case view' }).getByRole('button', { name: 'On vehicle' }).click()
  await expect(page.getByTestId('vehicle-empty')).toBeVisible()

  const vehicleSection = page.getByTestId('vehicle-section')
  const vehicleLoadResponse = page.waitForResponse((res) => res.url().includes('/api/vehicle-load') && res.request().method() === 'POST')
  await vehicleSection.locator('#vehicle-select').selectOption({ label: "40' container" })
  await vehicleLoadResponse

  const vehicleSummary = page.getByTestId('vehicle-summary')
  await expect(vehicleSummary).toContainText('pallets')
  await expect(vehicleSummary).toContainText('units')

  // --- Toggle "Rank by units per vehicle" --------------------------------------------------
  const rankResponse = page.waitForResponse((res) => res.url().includes('/api/vehicle-load') && res.request().method() === 'POST')
  await page.getByRole('switch', { name: 'Rank by units per vehicle' }).click()
  await rankResponse
  await expect(vehicleSummary).toBeVisible()

  // --- Share link opens the same view in a new page -----------------------------------------
  await page.getByRole('button', { name: 'Share link' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible()
  const clipboardText = await page.evaluate(() => navigator.clipboard.readText())
  expect(clipboardText).toMatch(/#s=/)

  const sharedPage = await context.newPage()
  await sharedPage.goto(clipboardText)
  await expect(sharedPage.getByRole('group', { name: 'Case view' }).getByRole('button', { name: 'On vehicle' })).toHaveAttribute('aria-pressed', 'true', { timeout: 15000 })
  await expect(sharedPage.getByTestId('vehicle-summary')).toBeVisible({ timeout: 15000 })
  await sharedPage.close()

  // --- PDF contains the vehicle page (report_case.py: 2 pages normally, 3 with vehicle_load) -
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'PDF' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('case-report.pdf')
  const pdfPath = await download.path()
  expect(pdfPath).not.toBeNull()
  const pdfBytes = readFileSync(pdfPath!)
  expect(pdfBytes.subarray(0, 5).toString('latin1')).toBe('%PDF-')
  expect(countPdfPages(pdfBytes)).toBe(3)

  // --- In the pallet tool, pick 53' dry van -> On vehicle shows "30 pallets" for the
  // starter case on the default GMA pallet ---------------------------------------------------
  await page.getByRole('button', { name: 'Pallet', exact: true }).click()
  await expect(page.getByTestId('solution-table')).toBeVisible()
  // Known product bug (not fixed here; see task-E1-report.md): the pallet tool's "Pallet
  // view" toggle is rendered twice (App.tsx's PalletAppBody and, redundantly, inside
  // Viewer3D.tsx itself), both bound to the same palletView state — `.first()` works
  // around the resulting strict-mode ambiguity without touching product code.
  await page.getByRole('button', { name: 'On vehicle' }).first().click()
  await expect(page.getByTestId('vehicle-empty')).toBeVisible()

  const palletVehicleResponse = page.waitForResponse((res) => res.url().includes('/api/vehicle-load') && res.request().method() === 'POST')
  await page.getByTestId('vehicle-section').locator('#vehicle-select').selectOption({ label: "53' dry van" })
  await palletVehicleResponse
  await expect(page.getByTestId('vehicle-summary')).toContainText('30 pallets')

  // --- Back in the Case Designer with the inner switched off: On vehicle + share link
  // round-trip too (v3 with inner: null) ------------------------------------------------------
  await page.getByRole('button', { name: 'Case design' }).click()
  const offDesignResponse = page.waitForResponse((res) => res.url().includes('/api/case-design') && res.request().method() === 'POST' && res.status() === 200)
  await innerSection.getByRole('switch', { name: 'Use an inner carton' }).click()
  await offDesignResponse

  await expect(table).toBeVisible()
  await expect(table.locator('tbody tr').first()).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('group', { name: 'Case view' }).getByRole('button', { name: 'On vehicle' })).toHaveAttribute('aria-pressed', 'true')
  await expect(vehicleSummary).toBeVisible()

  await page.getByRole('button', { name: 'Share link' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible()
  const clipboardText2 = await page.evaluate(() => navigator.clipboard.readText())
  const sharedPage2 = await context.newPage()
  await sharedPage2.goto(clipboardText2)
  // Share-hash decode -> re-design -> re-solve -> re-vehicle-load is a longer chain than the
  // other round trips above (criterion 11 §8 "back ... with the inner switched off"); give it
  // more room than the default 5s before the Case view toggle settles.
  await expect(sharedPage2.getByRole('group', { name: 'Case view' }).getByRole('button', { name: 'On vehicle' })).toHaveAttribute('aria-pressed', 'true', { timeout: 15000 })
  await expect(sharedPage2.getByTestId('vehicle-summary')).toBeVisible({ timeout: 15000 })
  // No "Units/inner"/"Inner size" columns once the inner is off (v3 with inner: null).
  await expect(sharedPage2.getByTestId('candidate-table').getByRole('columnheader', { name: /Inner size/ })).toHaveCount(0)
  await sharedPage2.close()

  // --- No console/page errors across the whole flow ------------------------------------------
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(consoleErrors, `console errors:\n${consoleErrors.join('\n')}`).toEqual([])
})

test('Failure states are legible: Designed-inner cap, DOOR_TOO_NARROW, On-vehicle empty state (criterion 12)', async ({ page, context }, testInfo) => {
  testInfo.setTimeout(testInfo.timeout * 2)
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  await page.goto('/')
  const origin = new URL(page.url()).origin
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })
  await page.getByRole('button', { name: 'Metric', exact: true }).click()

  // --- On vehicle before a vehicle is picked shows the empty-state prompt, not a blank
  // canvas (§9.1) — pallet tool, default starter case on the default GMA pallet --------------
  await expect(page.getByTestId('solution-table')).toBeVisible()
  // Known product bug (not fixed here; see task-E1-report.md): duplicate "Pallet view"
  // toggle (App.tsx + Viewer3D.tsx) — `.first()` sidesteps the strict-mode ambiguity.
  await page.getByRole('button', { name: 'On vehicle' }).first().click()
  const vehicleEmpty = page.getByTestId('vehicle-empty')
  await expect(vehicleEmpty).toBeVisible()
  await expect(vehicleEmpty).toContainText('Pick a vehicle')

  // --- DOOR_TOO_NARROW names the load's and the door's widths, with a custom vehicle whose
  // door is 1,000 mm (the starter case's footprint on the GMA pallet, ~1,219 × 1,016 mm, is
  // wider than 1,000 mm on both horizontal sides, so neither orientation fits the door) ------
  const vehicleSection = page.getByTestId('vehicle-section')
  await vehicleSection.locator('#vehicle-select').selectOption({ label: 'New vehicle…' })
  const dialog = page.getByRole('dialog', { name: 'New vehicle' })
  await dialog.getByLabel('Name', { exact: true }).fill('Narrow-door test vehicle')
  await dialog.getByLabel('Inside length', { exact: true }).fill('10000')
  await dialog.getByLabel('Inside width', { exact: true }).fill('2500')
  await dialog.getByLabel('Inside height', { exact: true }).fill('2600')
  await dialog.getByLabel('Door width', { exact: true }).fill('1000')
  await dialog.getByLabel('Door height', { exact: true }).fill('2200')
  await dialog.getByLabel('Payload', { exact: true }).fill('20000')

  const vehicleLoadResponse = page.waitForResponse((res) => res.url().includes('/api/vehicle-load') && res.request().method() === 'POST')
  await dialog.getByRole('button', { name: 'Save' }).click()
  await vehicleLoadResponse

  await expect(page.getByRole('status').filter({ hasText: "the door is 1,000 mm wide, so it can't go in either way round." })).toBeVisible()

  // --- A Designed-inner request over the cap shows the inline message on the count fields,
  // not a raw error: units per inner 2-12, inners per case 2-12, all uprights on ------------
  await page.getByRole('button', { name: 'Case design' }).click()
  await page.getByTestId('case-inner-section').getByRole('switch', { name: 'Use an inner carton' }).click()
  await expect(page.getByRole('tab', { name: 'Designed inner', exact: true })).toHaveAttribute('aria-selected', 'true')

  const productSection = page.getByTestId('case-product-section')
  await productSection.getByLabel('Width vertical').check()
  await productSection.getByLabel('Length vertical').check()

  const capResponse = page.waitForResponse((res) => res.url().includes('/api/case-design') && res.request().method() === 'POST' && res.status() === 422)
  await page.getByLabel('Units per inner').fill('2-12')
  await page.getByTestId('sizing-search').getByLabel('Inners per case').fill('2-12')
  await capResponse

  // The cap error surfaces only once React Query's default retry/backoff on the 422 settles
  // (not overridden to retry:false in useCaseDesign's useQuery) — a found product issue, not
  // fixed here per the implementer contract (see task-E1-report.md); a generous timeout keeps
  // this assertion correct rather than papering over a slow-but-eventually-right UI state.
  await expect(page.locator('#inner-units-per-inner-cap-error')).toContainText('30,000', { timeout: 15000 })
  await expect(page.locator('#sizing-counts-cap-error')).toContainText('30,000')

  // --- No console/page errors across the whole flow ------------------------------------------
  // "Failed to load resource: ... 422" entries are Chrome's own network-tab logging of the
  // *expected* 422s this test deliberately triggers (the Designed-inner cap) — inflated to 4
  // per request (1 + 3 retries) by the same found react-query retry/backoff issue noted above,
  // not a new failure. Every other console entry still fails the test, same as the other specs.
  const unexpectedConsoleErrors = consoleErrors.filter((e) => !/Failed to load resource.*422/.test(e))
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(unexpectedConsoleErrors, `console errors:\n${unexpectedConsoleErrors.join('\n')}`).toEqual([])
})
