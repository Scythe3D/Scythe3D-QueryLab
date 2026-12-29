import { expect, test } from '@playwright/test'
import { enterDemoWorkspace } from './helpers'

test('learn page evaluates a real SQL exercise', async ({ page }) => {
  await enterDemoWorkspace(page, '/learn')
  await expect(page.getByRole('heading', { name: 'Progressive SQLite exercises' })).toBeVisible()
  await expect(page.locator('.exercise-item').first()).toContainText('Select active products')

  const editor = page.locator('.exercise-editor .cm-content').first()
  await editor.click()
  await page.keyboard.press('Control+A')
  await page.keyboard.insertText("SELECT id, sku, name, price_cents FROM products WHERE status = 'active' ORDER BY name;")
  await page.getByRole('button', { name: 'Check answer' }).click()
  await expect(page.locator('.success-box')).toContainText('Correct')
  await expect(page.locator('.exercise-item').first().locator('.badge')).toContainText('completed')
})
