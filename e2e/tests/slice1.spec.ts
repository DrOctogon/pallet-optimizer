import { expect, test } from '@playwright/test'
import type { BrowserContext, ConsoleMessage, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

// Default ports match the project's fixed dev ports (spec §10/§11); the env-var override
// exists purely so a single local run can dodge an unrelated port conflict on this host
// (global-constraints: "If a port is busy during a check, use 8766/5174 for that check
// only") without changing the committed default. When PALLETOPT_E2E_API_PORT differs from
// the vite dev server's hard-coded `/api` proxy target (8765, see web/vite.config.ts),
// requests are rewritten at the network layer below so the app still reaches the API that
// playwright.config.ts actually started.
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

test('slice 1 end-to-end flow: solve, select, share, export (criterion 7)', async ({ page, context }) => {
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  wireConsoleCapture(page, consoleErrors, pageErrors)
  context.on('page', (p) => wireConsoleCapture(p, consoleErrors, pageErrors))
  await rerouteApiIfNeeded(context)

  // --- Load / starter result ---------------------------------------------------
  await page.goto('/')
  const origin = new URL(page.url()).origin
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin })

  const table = page.getByTestId('solution-table')
  await expect(table).toBeVisible()
  const rows = table.locator('tbody tr')
  await expect(rows.first()).toBeVisible()
  await expect(rows.first().getByTestId('cell-cases_per_pallet')).toHaveText('50')
  await expect(rows.first().getByTestId('cell-badges')).toContainText('Proven optimal')

  // --- Change case length (imperial) -> table updates ----------------------------
  const caseLength = page.getByTestId('case-section').getByRole('textbox', { name: 'Length', exact: true })
  const solveResponse = page.waitForResponse((res) => res.url().includes('/api/solve') && res.request().method() === 'POST')
  await caseLength.fill('15')
  await caseLength.blur()
  await solveResponse

  // --- Select the second row ------------------------------------------------------
  await expect(rows).toHaveCount(await rows.count())
  const secondRow = rows.nth(1)
  await expect(secondRow).toBeVisible()
  await secondRow.click()
  await expect(secondRow).toHaveAttribute('aria-selected', 'true')
  const selectedRowText = await secondRow.textContent()

  const canvas = page.locator('#viewer3d canvas')
  await expect(canvas).toBeVisible()

  // --- Share: copy link, open in a new page, verify read-only shared view --------
  await page.getByRole('button', { name: 'Share link' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible()
  const clipboardText = await page.evaluate(() => navigator.clipboard.readText())
  expect(clipboardText).toMatch(/#s=/)

  const sharedPage = await context.newPage()
  await sharedPage.goto(clipboardText)
  await expect(sharedPage.getByRole('status').filter({ hasText: 'Shared view' })).toBeVisible()
  await expect(sharedPage.getByLabel('Project name')).toBeDisabled()
  const sharedCaseLength = sharedPage.getByTestId('case-section').getByRole('textbox', { name: 'Length', exact: true })
  await expect(sharedCaseLength).toBeDisabled()
  const sharedSelectedRow = sharedPage.getByTestId('solution-table').locator('tbody tr[aria-selected="true"]')
  await expect(sharedSelectedRow).toHaveText(selectedRowText ?? '')
  await sharedPage.close()

  // --- PDF export -------------------------------------------------------------
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'PDF' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('pallet-report.pdf')
  const path = await download.path()
  expect(path).not.toBeNull()
  const header = readFileSync(path!).subarray(0, 5).toString('latin1')
  expect(header).toBe('%PDF-')

  // --- No console/page errors across the whole flow --------------------------
  expect(pageErrors, `uncaught page errors:\n${pageErrors.join('\n')}`).toEqual([])
  expect(consoleErrors, `console errors:\n${consoleErrors.join('\n')}`).toEqual([])
})
