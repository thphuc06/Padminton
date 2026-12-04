import { expect, test } from '@playwright/test'

// Pipeline smoke test: the SPA loads and reaches the API health endpoint.
test('home page shows that the server is online', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Padminton' })).toBeVisible()
  // The server status lives in the footer; pages may have their own loading status too.
  await expect(page.getByRole('contentinfo').getByRole('status')).toContainText('Máy chủ đang hoạt động', {
    timeout: 60_000,
  })
})
