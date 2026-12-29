import { expect, type Page } from '@playwright/test'

export async function enterDemoWorkspace(page: Page, path = '/') {
  await page.goto('/')
  await page.getByRole('button', { name: 'Try the demo workspace' }).click()
  await expect(page.getByRole('link', { name: 'Overview' })).toBeVisible()
  if (path !== '/') {
    await page.goto(path)
  }
}
