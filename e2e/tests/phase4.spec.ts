import { expect, test } from '@playwright/test'
import type { BrowserContext, ConsoleMessage, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Same port-override escape hatch as slice1.spec.ts/phase2.spec.ts/phase3.spec.ts (see
// slice1's header comment for the full rationale): only exercised when a local port is
// busy, never changes the committed default. Global constraints: this file runs against
// API 8769 / web 5177 (port 8765 is held by an unrelated serve.py).
const API_PORT = process.env.PALLETOPT_E2E_API_PORT ?? '8765'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ORDER_8_CSV = path.join(__dirname, '../fixtures/order-8.csv')
const ORDER_40_CSV = path.join(__dirname, '../fixtures/order-40.csv')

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

/** Same page-counting helper as phase3.spec.ts (see its header comment for the rationale):
 * counts real PDF page objects by scanning the raw bytes as latin1 text, no FlateDecode
 * inflation needed for reportlab's classic (non-xref-stream) PDFs. */
function countPdfPages(bytes: Buffer): number {
  const text = bytes.toString('latin1')
  const matches = text.match(/\/Type\s*\/Page(?!s)\b/g)
  return matches ? matches.length : 0
}

/** Replace-mode paste/import through `OrderGrid`'s own "Paste rows" button (spec §8), then
 * confirms the replace-N-rows prompt (the grid already has rows from the starter order or a
 * previous import, so Replace always needs the in-dialog confirm — P-I4). */
// Neither helper waits for a fresh `/api/mixed-pallet` network round trip: `useMixedPallet`
// keys its TanStack Query on `stableKey(inputs)` with `staleTime: Infinity` (useMixedPallet.ts),
// so replacing the grid with canonically-identical values (as the first paste below does,
// criterion 11's own starter X/Y/T) hits the cache and fires no new request at all. Callers
// instead assert the resulting UI state directly (auto-retrying `expect`s), which is correct
// whether or not a real fetch happened.
async function pasteRows(page: Page, csvText: string) {
  await page.getByRole('button', { name: 'Paste rows' }).click()
  const dialog = page.getByRole('dialog', { name: 'Paste and import rows' })
  await dialog.getByLabel('Paste rows').fill(csvText)
  // `exact: true`: the file input's own accessible name ("Import CSV file") otherwise also
  // matches a substring search for "Import".
  await expect(dialog.getByRole('button', { name: 'Import', exact: true })).toBeEnabled()
  await dialog.getByRole('button', { name: 'Import', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm' }).click()
  await expect(dialog).not.toBeVisible()
}

/** Replace-mode import through `OrderGrid`'s own "Import CSV" button (spec §8 "Paste and
 * import"), feeding a real file into the dialog's file input — the same path an export from
 * a real spreadsheet would take. */
async function importCsvFile(page: Page, filePath: string) {
  await page.getByRole('button', { name: 'Import CSV' }).click()
  const dialog = page.getByRole('dialog', { name: 'Paste and import rows' })
  await dialog.getByLabel('Import CSV file').setInputFiles(filePath)
  await expect(dialog.getByRole('button', { name: 'Import', exact: true })).toBeEnabled()
  await dialog.getByRole('button', { name: 'Import', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm' }).click()
  await expect(dialog).not.toBeVisible()
}

test('Mixed pallet end-to-end flow: paste, build list selects a layer, CSV imports (8 then 40 rows), share, save/reload, PDF (criterion 11)', async ({ page, context }, testInfo) => {
  // Multi-stage chain (paste -> two CSV imports -> share round trip -> save/reload -> PDF),
  // each its own debounced solve request against a single-worker uvicorn dev server under
  // `make e2e`'s default concurrency — same rationale as phase3.spec.ts's test.slow().
  testInfo.setTimeout(testInfo.timeout * 3)
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  await page.goto('/')
  const origin = new URL(page.url()).origin
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })

  // --- Switch to Metric (determinism, same convention as phase3.spec.ts) then Mixed pallet -
  await page.getByRole('button', { name: 'Metric', exact: true }).click()
  await page.getByRole('button', { name: 'Mixed pallet' }).click()
  await expect(page.getByTestId('order-grid-panel')).toBeVisible()

  // Starter order (criterion 11's X, Y, T) auto-solves once on mount; wait for it to settle
  // before the paste below so the two requests don't race.
  await expect(page.getByTestId('mixed-summary-line')).toHaveText('1 pallet (1 build) · 10 cases · at least 1 pallet · 15% of usable volume · 1 mixed layer')

  // --- Paste 3 rows: criterion 3's X, Y plus a top-only SKU T 300×200×150mm, 1kg, qty 2 ------
  const pasteCsv = [
    'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only',
    'X,,400,300,250,10,4,,,no',
    'Y,,400,300,250,8,4,,,no',
    'T,,300,200,150,1,2,,,yes',
  ].join('\n')
  await pasteRows(page, pasteCsv)

  // --- Summary says 1 pallet ------------------------------------------------------------------
  await expect(page.getByTestId('mixed-summary-line')).toHaveText('1 pallet (1 build) · 10 cases · at least 1 pallet · 15% of usable volume · 1 mixed layer')

  // --- The 3D shows three colours with a legend ---------------------------------------------
  await expect(page.locator('#viewer3d canvas')).toBeVisible()
  await expect(page.getByTestId('mixed-legend-X')).toBeVisible()
  await expect(page.getByTestId('mixed-legend-Y')).toBeVisible()
  await expect(page.getByTestId('mixed-legend-T')).toBeVisible()

  // R31/E1-I1: the legend's own `.mixed-legend-swatch` elements carry the actual colour
  // (`MixedLegend.tsx`'s `backgroundColor: MIXED_PALETTE[colorIndex]`) — assert the three
  // computed colours are pairwise distinct, not just that the swatches render at all (a bug
  // that rendered all three the same colour, or always grey/uninitialized, would otherwise
  // still pass).
  const swatchColor = (skuId: string) =>
    page.locator(`[data-testid="mixed-legend-${skuId}"] .mixed-legend-swatch`).evaluate((el) => getComputedStyle(el).backgroundColor)
  const [colorX, colorY, colorT] = await Promise.all([swatchColor('X'), swatchColor('Y'), swatchColor('T')])
  expect(new Set([colorX, colorY, colorT]).size, `expected 3 distinct swatch colours, got X=${colorX} Y=${colorY} T=${colorT}`).toBe(3)

  // --- The build list names layer 1 and layer 2 (T on top) ----------------------------------
  const buildList = page.getByTestId('build-list-B1')
  await expect(buildList).toContainText('Layer 1 · Mixed · 4 × X, 4 × Y')
  await expect(buildList).toContainText('Layer 2 · Top only · 2 × T')

  // --- The build-list line for layer 2 selects that layer in the 3D (sets the layer slider
  // to show exactly 2 layers from the deck up and switches to the top-down camera, §8) -------
  await buildList.getByRole('button', { name: /Layer 2/ }).click()
  await expect(page.getByLabel('Visible layers')).toHaveValue('2')

  // --- Import a CSV file of 8 rows shaped like a real spreadsheet export (UTF-8 BOM, CRLF,
  // a quoted name containing a comma, _mm/_kg headers) -> results update ----------------------
  await importCsvFile(page, ORDER_8_CSV)
  await expect(page.locator('#order-grid-row-count')).toHaveText('8 of 150 SKUs')
  // R25/R28 fixed the solver's order-8 regression (was 5 pallets/5 builds pre-stack-plan);
  // confirmed live against the running API 2026-10-27: 2 pallets (2 builds), 54 cases.
  await expect(page.getByTestId('mixed-summary-line')).toContainText('2 pallets (2 builds)')
  await expect(page.getByTestId('mixed-summary-line')).toContainText('54 cases')

  // --- R31/E1-I2: the fixture's whole reason for existing (BOM, CRLF, a quoted name with an
  // embedded comma, explicit-unit headers) is otherwise asserted only by proxy (aggregate row
  // count / summary numbers), which wouldn't catch a parser that mis-split the quoted
  // "Widget, Deluxe" field and shifted later columns by one but still summed to a plausible
  // total. Assert row 1's cells directly, one cell at a time, and that the first SKU cell
  // carries no leftover BOM character. -------------------------------------------------------
  const skuCell = page.getByLabel('Row 1 SKU')
  await expect(skuCell).toHaveValue('SKU-A')
  expect((await skuCell.inputValue()).codePointAt(0)).not.toBe(0xfeff)
  await expect(page.getByLabel('Row 1 Name')).toHaveValue('Widget, Deluxe')
  await expect(page.getByLabel('Row 1 Length (mm)')).toHaveValue('300')
  await expect(page.getByLabel('Row 1 Width (mm)')).toHaveValue('200')
  await expect(page.getByLabel('Row 1 Height (mm)')).toHaveValue('150')
  await expect(page.getByLabel('Row 1 Weight (kg)')).toHaveValue('5')
  await expect(page.getByLabel('Row 1 Qty')).toHaveValue('10')

  // --- Import a 40-row file -> legend and build list render, and every SKU past the 12th is
  // identifiable by its text label (the repeat-colour note's whole point, R11-adjacent) -------
  await importCsvFile(page, ORDER_40_CSV)
  await expect(page.locator('#order-grid-row-count')).toHaveText('40 of 150 SKUs')
  await expect(page.getByTestId('mixed-summary-line')).toContainText('1 pallet (1 build)')
  await expect(page.getByTestId('mixed-summary-line')).toContainText('80 cases')
  await expect(page.getByTestId('build-list-B1')).toBeVisible()
  await expect(page.getByTestId('mixed-legend-repeat-note')).toHaveText('Colours repeat after 12 SKUs — use the labels or hover')
  // SKU-36 and SKU-40 are past the 12th legend row (14 distinct SKUs land on the one build);
  // both must still be identifiable by their own text label, not just a (repeating) colour.
  await expect(page.getByTestId('mixed-legend-SKU-36')).toContainText('SKU-36')
  await expect(page.getByTestId('mixed-legend-SKU-40')).toContainText('SKU-40')

  // --- Share link opens the same view in a new page ------------------------------------------
  await page.getByRole('button', { name: 'Share link' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible()
  const clipboardText = await page.evaluate(() => navigator.clipboard.readText())
  expect(clipboardText).toMatch(/#s=/)

  const sharedPage = await context.newPage()
  await sharedPage.goto(clipboardText)
  await expect(sharedPage.getByRole('status').filter({ hasText: 'Shared view' })).toBeVisible({ timeout: 15000 })
  await expect(sharedPage.locator('#order-grid-row-count')).toHaveText('40 of 150 SKUs', { timeout: 15000 })
  await expect(sharedPage.getByTestId('mixed-summary-line')).toBeVisible({ timeout: 15000 })
  await sharedPage.close()

  // --- Save project, reload it ----------------------------------------------------------------
  await page.getByLabel('Project name').fill('Phase4 E2E mixed order')
  const saveResponse = page.waitForResponse((res) => res.url().includes('/api/projects') && res.request().method() === 'POST')
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await saveResponse
  await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toBeVisible()

  await page.reload()
  await page.getByRole('button', { name: 'Metric', exact: true }).click()
  await page.getByRole('button', { name: 'Mixed pallet' }).click()
  await page.getByRole('button', { name: 'Open' }).click()
  const openDialog = page.getByRole('dialog', { name: 'Open project' })
  // Wait for the dialog's own `listProjects()` GET to resolve and render the row before
  // clicking it (otherwise the click races the dialog's own mount-time fetch).
  const projectButton = openDialog.getByRole('button', { name: 'Phase4 E2E mixed order' })
  await expect(projectButton).toBeVisible()
  const openResponse = page.waitForResponse((res) => /\/api\/projects\/[^/]+$/.test(res.url()) && res.request().method() === 'GET')
  await projectButton.click()
  await openResponse
  await expect(page.locator('#order-grid-row-count')).toHaveText('40 of 150 SKUs')
  await expect(page.getByLabel('Project name')).toHaveValue('Phase4 E2E mixed order')

  // --- PDF downloads with a summary page and one page per build ------------------------------
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'PDF', exact: true }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('mixed-pallet-report.pdf')
  const pdfPath = await download.path()
  expect(pdfPath).not.toBeNull()
  const pdfBytes = readFileSync(pdfPath!)
  expect(pdfBytes.subarray(0, 5).toString('latin1')).toBe('%PDF-')
  // Spec §12/R22/R31.3: exact, not a loose bound. This fixture (40 SKU rows chunked at
  // MAX_SKU_ROWS_PER_PAGE=30 -> 2 intro pages, 1 build -> 1 build page) is 3 pages, confirmed
  // live 2026-10-27 against POST /api/mixed-pallet/report.pdf with this exact order. A bug that
  // silently dropped the build page (leaving only the two intro pages) would fail this.
  expect(countPdfPages(pdfBytes)).toBe(3)

  // --- No console/page errors across the whole flow ------------------------------------------
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(consoleErrors, `console errors:\n${consoleErrors.join('\n')}`).toEqual([])
})

test('Failure states are legible: the unplaceable-SKU banner (criterion 12)', async ({ page, context }) => {
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  await page.goto('/')
  await page.getByRole('button', { name: 'Metric', exact: true }).click()
  await page.getByRole('button', { name: 'Mixed pallet' }).click()
  await expect(page.getByTestId('mixed-summary-line')).toBeVisible()

  // --- A normal SKU plus one 1,300 × 1,100 × 200 mm SKU (too large a footprint for the GMA
  // pallet's 1,219 × 1,016 mm deck in any orientation, criterion 6) -> that SKU is dropped,
  // loudly, while the normal SKU still builds -------------------------------------------------
  const pasteCsv = [
    'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only',
    'SKU-OK,Normal Item,300,200,150,5,10,,,no',
    'SKU-BIG,Oversized Item,1300,1100,200,20,3,,,no',
  ].join('\n')
  await page.getByRole('button', { name: 'Paste rows' }).click()
  const dialog = page.getByRole('dialog', { name: 'Paste and import rows' })
  await dialog.getByLabel('Paste rows').fill(pasteCsv)
  await expect(dialog.getByRole('button', { name: 'Import', exact: true })).toBeEnabled()
  await dialog.getByRole('button', { name: 'Import', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm' }).click()
  await expect(dialog).not.toBeVisible()

  const banner = page.getByTestId('unplaceable-banner')
  await expect(banner).toBeVisible()
  await expect(banner).toContainText("SKU SKU-BIG is 1,300 × 1,100 mm; the pallet deck is 1,219 × 1,016 mm and mixed pallets don't overhang.")
  await expect(banner).toContainText('3 cases not placed.')
  // The normal SKU still builds despite the oversized one being dropped.
  await expect(page.getByTestId('build-table')).toContainText('B1')
  await expect(page.getByTestId('mixed-legend-SKU-OK')).toBeVisible()

  // --- No console/page errors across the whole flow -------------------------------------------
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(consoleErrors, `console errors:\n${consoleErrors.join('\n')}`).toEqual([])
})
