import { defineConfig, devices } from '@playwright/test'

// End-to-end tests (PA4 Table 2.5b, NFR-12): Chromium, Firefox and WebKit.
// Tests live in ./e2e as *.spec.ts. Viewports (360, 768, 1280, 1920 px) are set per test
// with test.use({ viewport }) or extra projects.
//
// PLAYWRIGHT_BASE_URL points at a deployed SPA (system test environment). Without it,
// Playwright serves the production build with `vite preview` on port 4173.
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:4173'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    timezoneId: 'Asia/Ho_Chi_Minh',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: 'npm run build && npm run preview -- --port 4173 --strictPort',
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
      },
})
