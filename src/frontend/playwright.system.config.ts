import { defineConfig, devices } from '@playwright/test'

// System and acceptance runs of PA4 Section 4 on the local stack (#176, see e2e-system/README.md).
// They reset the local database and set the test clock, so they run one at a time, only on
// Chromium, and never in CI (the CI suite is playwright.config.ts with ./e2e).
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:4173'

export default defineConfig({
  testDir: './e2e-system',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: 'list',
  use: {
    baseURL,
    trace: 'retain-on-failure',
    actionTimeout: 15_000, // a missing element fails the step instead of waiting for the test timeout
    screenshot: 'only-on-failure',
    timezoneId: 'Asia/Ho_Chi_Minh',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: 'npm run build && npm run preview -- --port 4173 --strictPort',
        url: baseURL,
        reuseExistingServer: true,
        timeout: 120_000,
      },
})
