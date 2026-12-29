import { expect, test } from '@playwright/test'
import { enterDemoWorkspace } from './helpers'

async function setEditorSql(page: import('@playwright/test').Page, sql: string) {
  const editor = page.locator('.workspace-center .cm-content').first()
  await editor.click()
  await page.keyboard.press('Control+A')
  await page.keyboard.insertText(sql)
}

test('workspace creates a database, runs SQL, explains a plan, saves, and exports', async ({ page }) => {
  await enterDemoWorkspace(page, '/workspace')
  await expect(page.locator('.brand')).toContainText('QueryLab')

  await page.getByRole('button', { name: 'New database' }).click()
  await page.getByLabel('Name').fill('E2E Practice')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('.database-card.active')).toContainText('E2E Practice')

  page.once('dialog', (dialog) => void dialog.accept('E2E Renamed'))
  await page.locator('.database-card.active').getByRole('button', { name: 'Rename' }).click()
  await expect(page.locator('.database-card.active')).toContainText('E2E Renamed')

  await setEditorSql(page, 'CREATE TABLE e2e_items (id INTEGER PRIMARY KEY, name TEXT, qty INTEGER);')
  await page.getByRole('button', { name: 'Run Ctrl+Enter' }).click()
  await page.getByRole('button', { name: 'Confirm and run' }).click()
  await expect(page.getByText(/1 rows changed|0 rows changed/)).toBeVisible()

  await setEditorSql(page, "INSERT INTO e2e_items(name, qty) VALUES ('Alpha', 2), ('Beta', 5);")
  await page.getByRole('button', { name: 'Run Ctrl+Enter' }).click()
  await page.getByRole('button', { name: 'Confirm and run' }).click()

  await setEditorSql(page, 'SELECT name, qty FROM e2e_items ORDER BY qty DESC;')
  await page.getByRole('button', { name: 'Run Ctrl+Enter' }).click()
  await expect(page.locator('.results-table')).toContainText('Beta')
  await expect(page.locator('.results-table')).toContainText('Alpha')

  await page.getByRole('button', { name: 'Explain plan' }).click()
  await page.getByRole('tab', { name: 'Plan' }).click()
  await expect(page.locator('.workspace-right')).toContainText('EXPLAIN')

  await page.getByRole('tab', { name: 'Saved' }).click()
  page.once('dialog', (dialog) => void dialog.accept('E2E saved query'))
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.locator('.saved-item')).toContainText('E2E saved query')

  await page.getByRole('tab', { name: 'History' }).click()
  await expect(page.locator('.history-item').first()).toContainText('SELECT name, qty')

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toContain('results.csv')

  page.once('dialog', (dialog) => void dialog.accept())
  await page.locator('.database-card.active').getByRole('button', { name: 'Delete' }).click()
  await expect(page.locator('.database-card').filter({ hasText: 'E2E Renamed' })).toHaveCount(0)
})
