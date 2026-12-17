# System and acceptance runs on the local stack (#175, #176)

Scripted runs of PA4 test cases (docs/test/test-cases.md) that follow the test steps in the browser and through the API, with the test clock and the scenario data of `supabase/scenarios/`. They **reset the local database** and set the server clock, so they are kept out of the CI suite (`e2e/`, `playwright.config.ts`) and run one at a time with `playwright.system.config.ts`.

| File | Test cases |
|---|---|
| `f01.spec.ts` | TC-70, TC-71, TC-72, TC-84 (F01 Accounts; TC-84 sets Player A's phone back afterwards; #175) |
| `f02.spec.ts` | TC-73 (F02 Court schedule; #175) |
| `f03.spec.ts` | TC-40, TC-41, TC-42, TC-43, TC-44, TC-45, TC-46, TC-74, TC-85 (F03 Direct booking) |
| `f04.spec.ts` | TC-47, TC-48, TC-49, TC-75 (F04 Booking cancellation) |
| `f05.spec.ts` | TC-50, TC-51, TC-52, TC-53, TC-76, TC-82, TC-83, TC-87 (F05 Court and price management, external bookings; TC-83 sets Player A's phone back afterwards) |
| `f06.spec.ts` | TC-54, TC-55, TC-56, TC-57, TC-77, TC-88 (F06 Recruitment posts; #175) |
| `f07.spec.ts` | TC-78 (F07 Recruitment board sorting by playing time) |
| `f10.spec.ts` | TC-90, TC-91 (F10 In-app notifications) |
| `f08.spec.ts` | TC-58, TC-59, TC-60, TC-61, TC-62, TC-79, TC-80, TC-81 (F08 Join requests and host review; TC-58 sets Player B's skill back afterwards) |
| `f09.spec.ts` | TC-63, TC-64, TC-65, TC-66, TC-86 (F09 Hold conversion; TC-64 changes the peak price and TC-65 suspends Court 2, both undone by the next reset; #175) |
| `nfr.spec.ts` | TC-69 (NFR-10 password storage: bcrypt hashes, no password in responses, the database or the container logs; the production part is `docs/test/production-checks.sql`; #175) |
| `support.ts` | reset, test clock, test-account tokens, direct API calls, database checks, screenshots |

## Run

Docker Desktop and the local Supabase stack running, the test accounts seeded (`python -m app.cli.seed accounts`), and the API in test mode:

```bash
docker compose up --build -d          # with APP_ENV=test (PowerShell: $env:APP_ENV="test")
cd src/frontend
# bash: load the variables the runs need from the local .env
set -a; eval "$(grep -E '^(TEST_PLAYER_PASSWORD|TEST_ADMIN_PASSWORD|SUPABASE_ANON_KEY|SUPABASE_URL)=' ../../.env | sed 's/^/export /')"; set +a
npm run test:system                    # all files
npm run test:system -- f04.spec.ts     # one feature
npm run test:system -- -g "TC-47"      # one test case
```

Each case writes its screenshots to `docs/test/screenshots/tc-NN/` and its step log (HTTP codes, database rows) to `src/frontend/test-results/system-runs.log`, which is the source for the "Actual result" column of `docs/test/test-report.md`. The local database is left with the data of the last case: reset it (`seed reset`) before other work, and set the test clock back (`python ../../scripts/tc_api.py clock --reset`).

The same runs serve the regression cycle (PA4 Section 2.7): after a fix, run the file of the feature again.
