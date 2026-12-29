import { expect, test } from '@playwright/test'
import { enterDemoWorkspace } from './helpers'

test('home page links to workspace and learning', async ({ page }) => {
  await enterDemoWorkspace(page)
  await expect(page.getByRole('heading', { name: 'QueryLab' })).toBeVisible()
  await page.getByRole('link', { name: 'Open workspace' }).click()
  await expect(page).toHaveURL(/\/workspace/)
  await page.getByRole('link', { name: 'Learn SQL' }).click()
  await expect(page).toHaveURL(/\/learn/)
})
