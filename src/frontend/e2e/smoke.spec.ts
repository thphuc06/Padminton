import { expect, test } from '@playwright/test'

// Pipeline smoke test: the SPA loads and reaches the API health endpoint.
test('home page shows that the server is online', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Padminton' })).toBeVisible()
  await expect(page.getByRole('status')).toContainText('Máy chủ đang hoạt động', { timeout: 60_000 })
})
