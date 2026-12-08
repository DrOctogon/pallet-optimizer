import { expect, test } from '@playwright/test'
import type { BrowserContext, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Phase 6 task 18 (spec §1, §8 criteria 9–11): shipping-quotes e2e against the deterministic
// `fake` carrier (PALLETOPT_QUOTES_FAKE=1, enabled only by e2e/playwright.config.ts's webServer
// env — never by `make dev`). Same port-override escape hatch as slice1/phase2/phase3/phase4
// (see slice1's header comment for the full rationale): only exercised when a local port is
// busy, never changes the committed default.
const API_PORT = process.env.PALLETOPT_E2E_API_PORT ?? '8765'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ORDER_8_CSV = path.join(__dirname, '../fixtures/order-8.csv')

// Obvious fake credential (global-constraints §12: "fixture credentials are obvious fakes" —
// same convention as `EZTK_fake_0000`/`client_secret_fake`), never a real secret.
const FAKE_API_KEY = 'EZTK_fake_0000'
const FAKE_HINT = '••••0000'

async function rerouteApiIfNeeded(context: BrowserContext) {
  if (API_PORT === '8765') return
  await context.route('**/api/**', (route) => {
    const url = new URL(route.request().url())
    url.port = API_PORT
    void route.continue({ url: url.toString() })
  })
}

/** Each spec in this file must be independent of the others even though they share one
 * `PALLETOPT_CREDENTIALS`/`PALLETOPT_DB` for the whole webServer run (brief: "Keep each spec
 * independent ... or clear via API in beforeEach"): deletes the fake carrier connection and
 * the quote history before every test, via the browser's own same-origin `fetch` (so the
 * request carries the page's own Origin header and passes `origin_guard`, spec §3.3/A-I1,
 * without this file needing to compute/send one by hand). A 404 on an already-disconnected
 * fake provider is expected and ignored. */
async function resetShippingState(page: Page) {
  await page.goto('/')
  await page.evaluate(async () => {
    await fetch('/api/carriers/fake', { method: 'DELETE' }).catch(() => undefined)
    await fetch('/api/quotes/history', { method: 'DELETE' }).catch(() => undefined)
  })
}

function openCarriers(page: Page) {
  return page.getByRole('button', { name: 'Carriers', exact: true }).click()
}

function carriersDialog(page: Page) {
  return page.getByRole('dialog', { name: 'Carriers' })
}

function closeCarriers(page: Page) {
  return carriersDialog(page).getByRole('button', { name: 'Close' }).click()
}

/** The fake provider's row (spec §1.1): scoped via the implicit ARIA `listitem` role of its
 * `<li>` inside the dialog's `<ul>` — a semantic role, not a CSS class or a test id, so this
 * keeps working across the CarriersDialog shell/body split another worker is doing in
 * parallel (brief: "use role/label-based selectors ... never CSS classes or test ids that
 * might move"). Filtered by its own visible label text ("Test carrier (fake)", spec §9/C10). */
function fakeRow(page: Page) {
  return carriersDialog(page).getByRole('listitem').filter({ hasText: 'Test carrier (fake)' })
}

/** Connects the fake carrier (spec §1.1 "Connect / Edit"): opens Carriers, fills its one
 * secret field ("API key", Test environment — the default radio), saves, and asserts the
 * hint/status without ever asserting on the typed secret value remaining anywhere. Leaves the
 * dialog open on the Carriers tab so the caller can run "Test connection" or close it. */
async function connectFakeCarrier(page: Page) {
  await openCarriers(page)
  const row = fakeRow(page)
  await row.getByRole('button', { name: 'Connect', exact: true }).click()
  await row.getByLabel('API key').fill(FAKE_API_KEY)
  await row.getByRole('button', { name: 'Save' }).click()
  await expect(row).toContainText(FAKE_HINT)
  await expect(row).toContainText('Connected · Test')
}

test.describe('Phase 6 shipping quotes (fake provider, PALLETOPT_QUOTES_FAKE=1)', () => {
  test.beforeEach(async ({ page }) => {
    await resetShippingState(page)
  })

  // --- Spec 1: Case designer -> connect + test the fake carrier -> top-5 quote ----------------
  test('Case design: connect/test the fake carrier, then "Quote shipping for top 5" (spec §1.1, §1.2 P-C1/P-M1, §1.4)', async ({ page, context }) => {
    await rerouteApiIfNeeded(context)

    await page.getByRole('button', { name: 'Case design' }).click()
    const candidateTable = page.getByTestId('candidate-table')
    await expect(candidateTable).toBeVisible()
    // The default search produces well more than 5 candidates (confirmed live), so "top 5"
    // always has 5 rows to rank, not a smaller leftover set.
    await expect(candidateTable.locator('tbody tr')).not.toHaveCount(0)

    // --- Connect the fake carrier, test it, then close the dialog (brief: "connect the fake
    // carrier, Test -> success -> close") ------------------------------------------------------
    await connectFakeCarrier(page)
    const row = fakeRow(page)
    await row.getByRole('button', { name: 'Test connection' }).click()
    await expect(row.getByRole('status')).toHaveText('Fake carrier OK')
    await closeCarriers(page)
    await expect(carriersDialog(page)).toHaveCount(0)

    // --- Quote shipping for top 5 (spec §1.2) ---------------------------------------------------
    const panel = page.getByTestId('shipping-panel')
    await expect(panel).toBeVisible()
    await panel.getByLabel('Ship from ZIP').fill('93101')
    await panel.getByLabel('Ship to ZIP').fill('10001')

    const top5Button = page.getByRole('button', { name: 'Quote shipping for top 5' })
    await expect(top5Button).toBeEnabled()
    await top5Button.click()

    const result = page.getByTestId('shipping-top5-results')
    await expect(result).toBeVisible()

    // 5 human-labelled rows, each "Rank #..." (spec §1.2's own task-15 follow-up label, not
    // the raw candidate_key).
    const rows = page.getByTestId(/^top5-row-\d+$/)
    await expect(rows).toHaveCount(5)
    for (let i = 0; i < 5; i++) {
      await expect(page.getByTestId(`top5-row-${i}`)).toContainText(/Rank #\d+/)
    }

    // Exactly one "Cheapest of these 5" badge (spec P-M1).
    await expect(page.getByText('Cheapest of these 5')).toHaveCount(1)

    // TEST indication: the panel-level banner and at least one per-row TEST badge (spec §1.4).
    await expect(result.getByText('Test rates are not real prices')).toBeVisible()
    await expect(result).toContainText('TEST')

    // Footer text verbatim (spec §1.4), minus the clock time which is asserted only as present.
    await expect(
      page.getByText(
        'They exclude insurance, signature and other options not shown. Final charges are set by the carrier.',
      ),
    ).toBeVisible()
    await expect(page.getByText(/^Quotes are estimates from your carrier accounts at /)).toBeVisible()
  })

  // --- Spec 2: Mixed pallet (order-8) -> freight panel -> LTL + compare modes -----------------
  test('Mixed pallet (order-8): handling units show class/density, LTL quote + compare modes + gated placeholders (spec §1.3, §3.1a)', async ({
    page,
    context,
  }, testInfo) => {
    testInfo.setTimeout(testInfo.timeout * 2)
    await rerouteApiIfNeeded(context)

    await page.getByRole('button', { name: 'Mixed pallet' }).click()
    await expect(page.getByTestId('mixed-summary-line')).toBeVisible()

    // Import order-8.csv (same fixture/flow as phase4.spec.ts's own CSV-file import: replace
    // the starter order via "Import CSV" + file input + Import + Confirm).
    await page.getByRole('button', { name: 'Import CSV' }).click()
    const dialog = page.getByRole('dialog', { name: 'Paste and import rows' })
    await dialog.getByLabel('Import CSV file').setInputFiles(ORDER_8_CSV)
    await expect(dialog.getByRole('button', { name: 'Import', exact: true })).toBeEnabled()
    await dialog.getByRole('button', { name: 'Import', exact: true }).click()
    await dialog.getByRole('button', { name: 'Confirm' }).click()
    await expect(dialog).not.toBeVisible()
    await expect(page.locator('#order-grid-row-count')).toHaveText('8 of 150 SKUs')
    await expect(page.getByTestId('mixed-summary-line')).toContainText('54 cases')

    // --- Handling units table shows class/density (spec §1.3, §2.3; needs no carrier) ---------
    const handlingTable = page.getByTestId('handling-unit-table')
    await expect(handlingTable).toBeVisible()
    await expect(handlingTable).toContainText(/Class \S+/)
    await expect(handlingTable).toContainText('lb/ft³')

    const freightPanel = page.getByTestId('freight-panel')
    await freightPanel.getByLabel('Ship from ZIP').fill('93101')
    await freightPanel.getByLabel('Ship to ZIP').fill('10001')
    await freightPanel.getByLabel('Also quote truckload').check()
    const quoteButton = freightPanel.getByRole('button', { name: 'Get freight quotes' })

    // --- Gated FedEx Freight / Loadsmart placeholder text present (spec §3.1a, verbatim) ------
    // Quoted with NO carrier connected: FedEx (ltl) and Loadsmart (ftl) are always gated
    // regardless of connection (engine R4), so their one-line reason renders in place of an
    // empty LTL/Truckload table instead of a generic "not connected" message.
    await expect(quoteButton).toBeEnabled()
    await quoteButton.click()
    const firstResult = page.getByTestId('freight-result')
    await expect(firstResult).toBeVisible()
    await expect(firstResult.getByText('FedEx Freight: available after connection setup')).toBeVisible()
    await expect(firstResult.getByText('Live truckload quotes: available after Loadsmart API access')).toBeVisible()

    // --- Connect the fake carrier (covers parcel/LTL/FTL, spec C10) and quote again -----------
    await connectFakeCarrier(page)
    await closeCarriers(page)
    await expect(carriersDialog(page)).toHaveCount(0)
    await expect(quoteButton).toBeEnabled()
    await quoteButton.click()

    const result = page.getByTestId('freight-result')
    await expect(result).toBeVisible()

    // --- LTL rows (spec §1.3: "an LTL table") --------------------------------------------------
    await expect(result.getByRole('heading', { name: 'LTL' })).toBeVisible()
    await expect(result.getByTestId('rate-line-0').first()).toBeVisible()

    // --- Compare-modes strip with exactly one cheapest chip (spec §1.3 "the cheapest
    // highlighted") -------------------------------------------------------------------------
    const compareModes = result.getByTestId('compare-modes')
    await expect(compareModes).toBeVisible()
    const cheapestChips = page.getByTestId(/^compare-chip-/).filter({ hasText: '(cheapest)' })
    await expect(cheapestChips).toHaveCount(1)
  })

  // --- Spec 3: Pallet tool -> 8 pallets -> freight estimate + LTL/Truckload quote -------------
  test('Pallet tool: "Pallets to ship" 8 shows trucks + linear ft, then LTL and Truckload quote sections (spec §1.3)', async ({
    page,
    context,
  }) => {
    await rerouteApiIfNeeded(context)

    await page.getByRole('button', { name: 'Pallet', exact: true }).click()
    await expect(page.getByTestId('solution-table')).toBeVisible()

    // A solution auto-selects on load (SolutionTable's own effect), so "Pallets to ship"
    // appears without an explicit row click.
    const palletCount = page.getByLabel('Pallets to ship')
    await expect(palletCount).toBeVisible()
    await palletCount.fill('8')

    // --- Estimates show trucks + linear ft (spec §2.3, no quote needed — estimates are free) -
    const summary = page.getByTestId('shipment-summary')
    await expect(summary).toContainText('Total pallets')
    await expect(summary).toContainText('8')
    await expect(summary.getByText('Linear feet')).toBeVisible()
    await expect(summary).toContainText(/\d+(\.\d+)? ft/)
    await expect(summary.getByText("Trucks needed (53' dry van)")).toBeVisible()
    await expect(summary).toContainText(/\d+ trucks?/)

    // --- Connect the fake carrier and quote (8 pallets ≥ the 6-pallet FTL-suggest threshold,
    // spec §2.3/§2.4, so Truckload is requested automatically without ticking the checkbox) ---
    await connectFakeCarrier(page)
    await closeCarriers(page)
    await expect(carriersDialog(page)).toHaveCount(0)

    await page.getByLabel('Ship from ZIP').fill('93101')
    await page.getByLabel('Ship to ZIP').fill('10001')
    const quoteButton = page.getByRole('button', { name: 'Get freight quotes' })
    await expect(quoteButton).toBeEnabled()
    await quoteButton.click()

    const result = page.getByTestId('freight-result')
    await expect(result).toBeVisible()
    await expect(result.getByRole('heading', { name: 'LTL' })).toBeVisible()
    await expect(result.getByRole('heading', { name: 'Truckload' })).toBeVisible()
  })

  // --- Spec 4: Carriers — the secret never leaks; Disconnect clears the connected state --------
  test('Carriers: save shows only a hint (never the secret); Disconnect -> not-connected on quote panels (spec §1.1, §7, criterion 3)', async ({
    page,
    context,
  }) => {
    await rerouteApiIfNeeded(context)

    await connectFakeCarrier(page)

    // Secret not in the DOM after save.
    expect(await page.content()).not.toContain(FAKE_API_KEY)
    expect(await page.evaluate(() => JSON.stringify({ ls: { ...localStorage }, ss: { ...sessionStorage } }))).not.toContain(
      FAKE_API_KEY,
    )

    // Close and reopen the dialog — still no secret anywhere, and the hint (never the secret)
    // is what's shown.
    await closeCarriers(page)
    await openCarriers(page)
    const row = fakeRow(page)
    await expect(row).toContainText(FAKE_HINT)
    expect(await page.content()).not.toContain(FAKE_API_KEY)
    expect(await page.evaluate(() => JSON.stringify({ ls: { ...localStorage }, ss: { ...sessionStorage } }))).not.toContain(
      FAKE_API_KEY,
    )

    // --- Delete (Disconnect) -> not-connected state on quote panels ---------------------------
    await row.getByRole('button', { name: 'Disconnect', exact: true }).click()
    await row.getByRole('button', { name: 'Confirm disconnect' }).click()
    await expect(row).toContainText('Not connected')
    await closeCarriers(page)

    await page.getByRole('button', { name: 'Case design' }).click()
    await expect(page.getByTestId('shipping-panel')).toBeVisible()
    await expect(page.getByTestId('shipping-not-connected')).toContainText('Not connected. Connect a parcel carrier to get quotes.')

    await page.getByRole('button', { name: 'Pallet', exact: true }).click()
    await expect(page.getByTestId('solution-table')).toBeVisible()
    await expect(page.getByTestId('freight-not-connected')).toContainText('Not connected. Connect an LTL or truckload carrier to get quotes.')

    // Still no secret anywhere after the whole flow.
    expect(await page.content()).not.toContain(FAKE_API_KEY)
  })

  // --- Spec 5: Quote history — the quote appears, and the CSV export has the lane + amount ----
  test('History: a quote appears in the History tab, and its CSV export has the lane ZIPs and an amount column (spec §1.5, §6)', async ({
    page,
    context,
  }) => {
    await rerouteApiIfNeeded(context)

    await connectFakeCarrier(page)
    await closeCarriers(page)
    await expect(carriersDialog(page)).toHaveCount(0)

    // One parcel quote for the selected candidate (spec §1.2 "Quote this case").
    await page.getByRole('button', { name: 'Case design' }).click()
    await expect(page.getByTestId('candidate-table')).toBeVisible()
    await page.getByTestId('candidate-table').locator('tbody tr').first().click()
    const panel = page.getByTestId('shipping-panel')
    await panel.getByLabel('Ship from ZIP').fill('93101')
    await panel.getByLabel('Ship to ZIP').fill('10001')
    const getQuotesButton = page.getByRole('button', { name: 'Get parcel quotes' })
    await expect(getQuotesButton).toBeEnabled()
    await getQuotesButton.click()
    await expect(page.getByTestId('shipping-result')).toBeVisible()

    // --- The quote appears in the History tab (spec §1.5) --------------------------------------
    await openCarriers(page)
    await carriersDialog(page).getByRole('tab', { name: 'History' }).click()
    // The history row is a single `<button aria-expanded>` whose own text content (its
    // accessible name) already carries the lane ZIPs, tool and provider — a role/name query,
    // not a CSS class, so it stays stable regardless of how the row's markup is refactored.
    const historyButton = carriersDialog(page).getByRole('button', { name: /93101.*10001/ })
    await expect(historyButton).toBeVisible()
    await expect(historyButton).toContainText('93101')
    await expect(historyButton).toContainText('10001')
    await expect(historyButton).toContainText('case')
    await expect(historyButton).toContainText('fake')

    // --- CSV download contains the lane ZIPs and an amount column (spec §6: `amount_usd`) ----
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('link', { name: 'Export CSV' }).click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toBe('quote-history.csv')
    const csvPath = await download.path()
    expect(csvPath).not.toBeNull()
    const csvText = readFileSync(csvPath!, 'utf-8')
    const [header, ...rows] = csvText.trim().split('\n')
    expect(header).toContain('amount_usd')
    expect(header).toContain('from_zip')
    expect(header).toContain('to_zip')
    expect(rows.length).toBeGreaterThan(0)
    expect(rows.some((r) => r.includes('93101') && r.includes('10001'))).toBe(true)
    // No secret ever reaches the CSV either.
    expect(csvText).not.toContain(FAKE_API_KEY)
  })
})
