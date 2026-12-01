# Deployment setup (one-time, manual)

These steps configure the hosted services used by `.github/workflows/deploy.yml` (production) and `.github/workflows/preview.yml` (pull-request previews). Hosting is free (PA3 ADR-005, NFR-14). Never paste a key, password or hook URL into an issue, a commit or a chat. Store them only in the service dashboards and in GitHub secrets (PA4 TM6).

Order: **Supabase → Render → Vercel → GitHub**. Each later step needs values from the earlier ones.

## 1. Supabase (production project)

1. At <https://supabase.com/dashboard>, create a project:
   - name `padminton-prod`;
   - region Southeast Asia (Singapore);
   - a strong **database password**. Save it in a password manager; it becomes `SUPABASE_DB_PASSWORD`.
2. Note the **project ref**: the `xxxxxxxx` in `https://supabase.com/dashboard/project/xxxxxxxx`. It becomes `SUPABASE_PROJECT_REF`.
3. **Project Settings → API Keys**: copy the publishable (anon) key and the secret (service_role) key. They go to Render and Vercel (steps 2 and 3), not to GitHub.
4. **Project Settings → Database → Connection string → Session pooler**: copy the URI. Render only reaches IPv4, and the direct connection is IPv6, so use the pooler. Replace `postgresql://` with `postgresql+psycopg://` and put in the password. This is the API's `DATABASE_URL`.
5. **Authentication → Sign In / Providers**:
   - **Allow new users to sign up: OFF**. Public sign-up is disabled (ADR-002); players register through the API.
   - Email provider: **Confirm email: OFF** (CON-04).
   - Password: minimum length **8**, requirement **letters and digits** (FR-01).
6. Create an access token: avatar → **Account preferences → Access Tokens → Generate new token** (name `github-actions-padminton`). It becomes `SUPABASE_ACCESS_TOKEN`.
7. Check that public sign-up is really off. With the anon key, this must answer HTTP 422 "Signups not allowed":

   ```bash
   curl -s -X POST "https://<ref>.supabase.co/auth/v1/signup" \
     -H "apikey: <anon key>" -H "Content-Type: application/json" \
     -d '{"email":"probe@test.invalid","password":"abcd1234"}'
   ```

The schema is applied by `deploy.yml` (`supabase db push`). The base configuration and the test accounts are loaded once with the **Bootstrap** workflow. Never with `deploy.yml`.

## 2. Render (API web service)

1. At <https://dashboard.render.com>, choose **New → Web Service** and connect the GitHub repository `thphuc06/Padminton`.
2. Settings:

   | Field | Value |
   |---|---|
   | Name | `padminton-api` (the URL becomes `https://padminton-api.onrender.com`; if the name is taken, use the URL Render shows) |
   | Language | **Docker** |
   | Branch | `main` |
   | Root Directory | `src/backend` |
   | Dockerfile Path | `./Dockerfile` (Docker context `.`) |
   | Instance Type | **Free** |
   | Region | Singapore |

3. **Advanced**:
   - **Health Check Path** `/health`.
   - **Auto-Deploy: Off**. Only GitHub Actions deploys, after CI passes.
4. **Environment variables**:

   | Key | Value |
   |---|---|
   | `APP_ENV` | `production` (never `test`: the test clock must not exist here, TR2) |
   | `SUPABASE_URL` | `https://<ref>.supabase.co` |
   | `SUPABASE_ANON_KEY` | publishable / anon key |
   | `SUPABASE_SERVICE_ROLE_KEY` | secret / service_role key |
   | `DATABASE_URL` | session-pooler URI from step 1.4 (`postgresql+psycopg://…`) |
   | `CORS_ORIGINS` | the production web URL, e.g. `https://padminton.vercel.app` |

   Leave `SUPABASE_JWT_SECRET` unset; hosted projects are verified through JWKS.
5. Create the service. Its first build deploys the current `main`. Then go to **Settings → Deploy Hook** and copy the URL. It becomes the GitHub secret `RENDER_DEPLOY_HOOK_URL`.
6. Check `https://<api>/health` returns `{"status":"ok", ...}` and `https://<api>/test/clock` returns 404.

## 3. Vercel (web client)

1. At <https://vercel.com/new>, import `thphuc06/Padminton`:
   - **Root Directory** `src/frontend`;
   - Framework **Vite** (build `npm run build`, output `dist`).
2. **Settings → Environment Variables**:

   | Key | Production | Preview |
   |---|---|---|
   | `VITE_API_BASE_URL` | production API URL | test API URL (`https://padminton-api-test.onrender.com`) |
   | `VITE_SUPABASE_URL` | production project URL | test project URL |
   | `VITE_SUPABASE_ANON_KEY` | production anon key | test anon key |

3. Git auto-deployments are already disabled by `"git": { "deploymentEnabled": false }` in `src/frontend/vercel.json`, so only GitHub Actions deploys. The import itself may create one first deployment; that is fine.
4. Get the IDs. Run this once locally; it creates `src/frontend/.vercel/project.json`, which is git-ignored:

   ```bash
   cd src/frontend
   npx vercel@68.0.0 link
   cat .vercel/project.json   # {"orgId": "...", "projectId": "..."}
   ```

   `orgId` becomes `VERCEL_ORG_ID` and `projectId` becomes `VERCEL_PROJECT_ID`.
5. **Account Settings → Tokens → Create** (scope: your account, no expiry or the end of the course). It becomes `VERCEL_TOKEN`.
6. Note the production domain (e.g. `https://padminton.vercel.app`). It becomes `WEB_BASE_URL` and the API's `CORS_ORIGINS`.

## 4. GitHub

**Settings → Secrets and variables → Actions**, and **Settings → Environments**.

### Repository level (shared by deploy, preview and test environment)

| Name | Kind | Value |
|---|---|---|
| `VERCEL_TOKEN` | secret | step 3.5 |
| `SUPABASE_ACCESS_TOKEN` | secret | step 1.6 (one token for both Supabase projects) |
| `VERCEL_ORG_ID` | variable | step 3.4 |
| `VERCEL_PROJECT_ID` | variable | step 3.4 |

### Environment `production`

Create the environment **production**. Optionally restrict deployment branches to `main`.

| Name | Kind | Value |
|---|---|---|
| `SUPABASE_DB_PASSWORD` | secret | step 1.1 |
| `SUPABASE_PROJECT_REF` | variable | step 1.2 |
| `SUPABASE_URL` | variable | `https://<ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | secret | step 1.3 (used only by the Bootstrap workflow) |
| `DATABASE_URL` | secret | step 1.4 (used only by the Bootstrap workflow) |
| `TEST_ADMIN_PASSWORD`, `TEST_PLAYER_PASSWORD` | secret | passwords of the test accounts on production (≥ 8 characters, letters and digits) |
| `RENDER_DEPLOY_HOOK_URL` | secret | step 2.5 |
| `API_BASE_URL` | variable | e.g. `https://padminton-api.onrender.com` |
| `WEB_BASE_URL` | variable | e.g. `https://padminton.vercel.app` |

### Environment `test`

Create the environment **test** with the **same names**, filled with the values of the test project and the test service (section 6). It needs everything above except `WEB_BASE_URL`.

### Branch protection

After the CI pull request is merged, go to **Settings → Branches → `main` → Edit**, enable **Require status checks to pass**, and add `lint`, `backend-tests`, `frontend-build` and `e2e`.

## 5. First deployment

```bash
gh workflow run deploy.yml -f dry_run=true    # read-only plan: pending migrations, current API, Vercel build
gh workflow run deploy.yml -f dry_run=false   # real deployment of main
gh workflow run bootstrap.yml -f target=production -f dry_run=false   # once: venue, prices, courts, test accounts
```

After that, every merge into `main` deploys automatically once CI succeeds. The job summary shows the commit, URLs and smoke-check result.

## 6. System test environment (PA4 Table 2.5a)

1. **Supabase**: create a second project `padminton-test` exactly as in section 1. The free plan allows two active projects (TR7). Apply the same Auth settings, especially sign-up OFF.
2. **Render**: create a second web service `padminton-api-test` exactly as in section 2, with these differences:
   - `APP_ENV=test`, which enables the test clock;
   - the Supabase values of the test project;
   - `CORS_ORIGINS` empty and `CORS_ORIGIN_REGEX=https://padminton-[a-z0-9-]+\.vercel\.app`, so the Vercel previews can call it. Adapt the prefix to your Vercel project name.

   Copy its deploy hook.
3. **Vercel**: the *Preview* environment variables (section 3.2) point at this test API and the test project.
4. **GitHub**: fill the environment `test` (section 4).
5. First run, then before each test session:

   ```bash
   gh workflow run deploy-test-env.yml -f dry_run=false -f reset_data=false
   gh workflow run bootstrap.yml -f target=test -f dry_run=false
   gh workflow run deploy-test-env.yml -f dry_run=false -f reset_data=true -f session_date=2026-12-04
   ```

   The summary shows the test API URL, the preview URL and test date **D** (session + 7 days). Book a time slot on the task board first, because only one tester uses the environment at a time (TR4).

Cold start: the free Render service sleeps after 15 minutes idle and needs up to about 90 s to wake. Call `/health` a few minutes before tests and demos (PA4 TR6).
