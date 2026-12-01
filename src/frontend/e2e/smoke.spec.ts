import { expect, test } from '@playwright/test'

// Pipeline smoke test: the SPA loads and reaches the API health endpoint.
// It keeps the e2e job exercising the whole stack until the use-case scenarios are added.
test('home page shows that the server is online', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Padminton' })).toBeVisible()
  await expect(page.getByRole('status')).toContainText('Server is online', { timeout: 60_000 })
})
