# End-to-end tests (Playwright)

Owner: Linh (PA4 Table 2.8b). Add tests as `e2e/<use-case>.spec.ts`, for example `uc05-direct-booking.spec.ts`.

The CI job `e2e` runs them on Chromium, Firefox and WebKit against the seeded local Supabase stack and the API image started with `APP_ENV=test`, so the test clock is available:

```ts
await request.put(`${process.env.API_BASE_URL}/test/clock`, {
  data: { now: '2026-12-08T10:15:00+07:00' },
})
```

Run locally (API and Supabase running, see the README):

```bash
cd src/frontend
npx playwright install chromium firefox webkit
npm run e2e
```

There is no hosted system test environment: the team runs only production (see the root README, "Environments: production only"). Run the suite locally as above, or let CI run it on every pull request. Do not point the suite at production, because it writes and resets data.
