import { expect, test } from '@playwright/test'
import type { BrowserContext, ConsoleMessage, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

// Same port-override escape hatch as slice1.spec.ts (see its header comment for the full
// rationale): only exercised when a local port is busy, never changes the committed default.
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

test('case designer end-to-end flow: design, select, on-pallet, share, PDF, my cases (criterion 8)', async ({ page, context }) => {
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  await page.goto('/')
  const origin = new URL(page.url()).origin
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })

  // --- Switch display units to Metric (pallet mode's unit toggle, still on screen at
  // startup), then switch to Case design --------------------------------------------------
  await page.getByRole('button', { name: 'Metric', exact: true }).click()
  await page.getByRole('button', { name: 'Case design' }).click()

  // --- Enter product 100 × 50 × 200 mm, 0.5 kg; count 12 (brief §1 criterion 8) -----------
  const productSection = page.getByTestId('case-product-section')
  await productSection.getByRole('textbox', { name: 'Length', exact: true }).fill('100')
  await productSection.getByRole('textbox', { name: 'Width', exact: true }).fill('50')
  await productSection.getByRole('textbox', { name: 'Height', exact: true }).fill('200')
  await productSection.getByRole('textbox', { name: 'Weight', exact: true }).fill('0.5')

  const designResponse = page.waitForResponse((res) => res.url().includes('/api/case-design') && res.request().method() === 'POST')
  await page.getByTestId('sizing-search').getByLabel('Counts').fill('12')
  await designResponse

  // --- Wait for the table; assert the 4 × 3 × 1 row at 1,224 units/pallet (criterion-1
  // outside 408 × 158 × 216, contract rank 4 — the live run's exact rank among ties isn't
  // asserted here; the arrangement + units/pallet pair already identify the row uniquely) --
  const table = page.getByTestId('candidate-table')
  await expect(table).toBeVisible()
  const targetRow = table.locator('tbody tr').filter({ hasText: '4 × 3 × 1' })
  await expect(targetRow).toHaveCount(1)
  await expect(targetRow.getByTestId('cell-units_per_pallet')).toHaveText('1,224')

  // --- Select it; assert the "In case" canvas appears -------------------------------------
  await targetRow.click()
  await expect(targetRow).toHaveAttribute('aria-selected', 'true')
  const caseCanvas = page.locator('#case-viewer3d-canvas canvas')
  await expect(caseCanvas).toBeVisible()
  // Compared by candidate key (the row's data-testid), not full text: a freshly opened
  // share-link tab starts at the default (imperial) unit system regardless of this page's
  // current Metric display, so unit-dependent cells (outside size, board/unit, weight)
  // legitimately render different text for the very same selected candidate.
  const selectedRowKey = await targetRow.getAttribute('data-testid')

  // --- Switch to "On pallet"; assert the on-pallet summary shows 102 cases ---------------
  const palletSolveResponse = page.waitForResponse((res) => res.url().includes('/api/solve') && res.request().method() === 'POST')
  await page.getByRole('button', { name: 'On pallet' }).click()
  await palletSolveResponse
  await expect(page.getByTestId('pallet-summary')).toContainText('102')

  // --- Share: copy link, open in a new page, verify the same selection round-trips -------
  await page.getByRole('button', { name: 'Share link' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible()
  const clipboardText = await page.evaluate(() => navigator.clipboard.readText())
  expect(clipboardText).toMatch(/#s=/)

  const sharedPage = await context.newPage()
  await sharedPage.goto(clipboardText)
  await expect(sharedPage.getByRole('button', { name: 'On pallet' })).toHaveAttribute('aria-pressed', 'true')
  const sharedSelectedRow = sharedPage.getByTestId('candidate-table').locator('tbody tr[aria-selected="true"]')
  await expect(sharedSelectedRow).toHaveAttribute('data-testid', selectedRowKey ?? '')
  await expect(sharedPage.getByTestId('pallet-summary')).toContainText('102')
  await sharedPage.close()

  // --- PDF export: non-empty, starts with %PDF ---------------------------------------------
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'PDF' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('case-report.pdf')
  const pdfPath = await download.path()
  expect(pdfPath).not.toBeNull()
  const pdfBytes = readFileSync(pdfPath!)
  expect(pdfBytes.length).toBeGreaterThan(0)
  expect(pdfBytes.subarray(0, 5).toString('latin1')).toBe('%PDF-')

  // --- My cases: save the selected candidate, switch to the My cases tab, tick it plus
  // "16 × 12 × 12 in", assert 2+ rows --------------------------------------------------------
  const saveButton = targetRow.getByRole('button', { name: /Save this case|Saved/ })
  const createCaseResponse = page.waitForResponse((res) => res.url().includes('/api/cases') && res.request().method() === 'POST')
  await saveButton.click()
  await createCaseResponse
  await expect(saveButton).toHaveText('Saved')

  await page.getByRole('tab', { name: 'My cases' }).click()
  const library = page.getByTestId('sizing-library')
  const libraryDesignResponse = page.waitForResponse((res) => res.url().includes('/api/case-design') && res.request().method() === 'POST')
  // The saved case's name embeds the candidate's exact (solver-rounded) outside dims, e.g.
  // "Case 408.1 × 158.8 × 217.6" — matched by its "Case 408" prefix rather than hardcoding
  // the decimals, which depend on solver rounding not asserted elsewhere in this test.
  await library.getByLabel(/^Case 408.*\(outside\)$/).check()
  await library.getByLabel('16 × 12 × 12 in (standard)').check()
  await libraryDesignResponse

  const libraryTable = page.getByTestId('candidate-table')
  await expect(libraryTable).toBeVisible()
  await expect.poll(async () => await libraryTable.locator('tbody tr').count()).toBeGreaterThanOrEqual(2)

  // --- Pallet mode: pick "16 × 12 × 12 in" via the slice 1 preset picker (outside basis);
  // assert the outside Length field shows 16.31 in (414.4 mm) and a result appears ----------
  await page.getByRole('button', { name: 'Pallet', exact: true }).click()
  await page.getByRole('button', { name: 'Imperial', exact: true }).click()

  const palletSolveResponse2 = page.waitForResponse((res) => res.url().includes('/api/solve') && res.request().method() === 'POST')
  await page.getByLabel('Standard case size').selectOption({ label: '16 × 12 × 12 in' })
  await palletSolveResponse2

  const caseSection = page.getByTestId('case-section')
  await expect(caseSection.getByRole('textbox', { name: 'Length', exact: true })).toHaveValue('16.31')

  const solutionTable = page.getByTestId('solution-table')
  await expect(solutionTable).toBeVisible()
  await expect(solutionTable.locator('tbody tr').first()).toBeVisible()

  // --- No console/page errors across the whole flow ----------------------------------------
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(consoleErrors, `console errors:\n${consoleErrors.join('\n')}`).toEqual([])
})
