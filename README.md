# Padminton

[![CI](https://github.com/thphuc06/Padminton/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/thphuc06/Padminton/actions/workflows/ci.yml)
[![Deploy](https://github.com/thphuc06/Padminton/actions/workflows/deploy.yml/badge.svg)](https://github.com/thphuc06/Padminton/actions/workflows/deploy.yml)

Padminton – a web application that helps badminton players book courts and find other players to join their games.

Team T05 · Introduction to Software Engineering · University of Science, VNU-HCM (HCMUS).

- Discord: https://discord.gg/jr5eK5pS3z
- Task board: https://github.com/users/thphuc06/projects/2

## Team

| Name | Role | GitHub |
|---|---|---|
| Linh | Project Manager | [@nnkhlh376](https://github.com/nnkhlh376) |
| Loan | Business Analyst | [@Bloan0908](https://github.com/Bloan0908) |
| Minh | Developer | [@minhnguyen1210](https://github.com/minhnguyen1210) |
| Phúc | Designer / DevOps | [@thphuc06](https://github.com/thphuc06) |

## Planned tech stack

To be confirmed in PA1 §3.2.

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript |
| Backend | Python + FastAPI |
| Database & storage | PostgreSQL and Storage on Supabase |
| Testing | pytest + Playwright |
| CI/CD | GitHub Actions |
| Hosting | Vercel (frontend), Docker + Render (API) |

## Repository structure

| Path | Content |
|---|---|
| `/src/backend` | FastAPI API (Python 3.12), Dockerfile |
| `/src/frontend` | React + TypeScript SPA (Vite), Playwright tests in `e2e/` |
| `/supabase` | Supabase CLI project: `migrations/` (schema), `seed.sql` (base configuration), `scenarios/` (test data) |
| `/scripts` | CI/CD helpers: local `.env`, coverage gate, smoke check |
| `/docs/deployment` | Hosting setup (Supabase, Render, Vercel, GitHub) |
| `/docs/management` | Project plan; weekly status reports in `/docs/management/weekly/W02` … `/W10` |
| `/docs/requirements` | Vision, SRS, use cases, mockups |
| `/docs/design` | Architecture (C4), ADRs, UML models, UI design |
| `/docs/test` | Test plan, test cases, test reports |
| `/docs/ai-usage` | AI usage logs |
| `/pa/PA1` … `/pa/PA5` | One sub-folder per PA submission (PDF + source files) |
| `/.github` | GitHub Actions: CI/CD workflows and Discord notifications |

### How the code maps to the PA3 architecture

| PA3 element | Code |
|---|---|
| Single-page application (C4 container) | `src/frontend/` |
| API Application, API layer: routers, Accounts & Access Control | `src/backend/app/api/` (`deps.py`: JWT check, 401) |
| Service layer: BookingService, RecruitmentService, ScheduleService … | `src/backend/app/services/` |
| Domain: entities, IntervalPolicy, PricePolicy, AccessPolicy, PolicyParameters | `src/backend/app/domain/` |
| Data access: RepositorySet, UnitOfWork | `src/backend/app/repositories/` |
| Adapters: TokenAdapter (Supabase Auth), ImageStore (Supabase Storage) | `src/backend/app/adapters/` |
| Clock & Policy Parameters (ADR-004) | `src/backend/app/core/clock.py`, `app/domain/policy_parameters.py` |
| Database, File Storage (PA3 Section 5) | `supabase/migrations/` |
| Deployment (PA3 Figure 3.5, ADR-005) | `src/backend/Dockerfile`, `.github/workflows/` |

## Setup

Prerequisites:

- Git
- Python 3.12
- Node.js LTS
- Docker Desktop

Clone the repository:

```bash
git clone https://github.com/thphuc06/Padminton.git
cd Padminton
```

### Local setup

Extra tools: [uv](https://docs.astral.sh/uv/) (Python package manager). The Supabase CLI runs through `npx`, so it needs no separate install.

```
src/backend/    FastAPI API (api → services → repositories; domain, adapters, core)
src/frontend/   React + TypeScript SPA (Vite)
supabase/       Supabase CLI project: config.jsonc, migrations/, seed.sql
scripts/        Helper scripts (local .env, seeding)
```

1. Start the local Supabase stack (Docker Desktop must be running) and write `.env`:

   ```bash
   npx supabase start
   npx supabase status -o json | python scripts/local_env.py
   ```

   `.env` is git-ignored. `.env.example` lists every variable.

   `supabase start` and `npx supabase db reset` build the schema from `supabase/migrations` and load the base configuration from `supabase/seed.sql`. To create the test accounts (PA4 Table 2.5c), add `TEST_ADMIN_PASSWORD` and `TEST_PLAYER_PASSWORD` to `.env` (at least 8 characters with letters and digits; the team shares them privately), then run:

   ```bash
   cd src/backend
   uv run --env-file ../../.env python -m app.cli.seed accounts
   ```

2. Run the API in Docker against the local stack:

   ```bash
   docker compose up --build
   ```

   It serves `http://localhost:8000/health` and the API docs at `http://localhost:8000/docs`.

3. Run the web client:

   ```bash
   cd src/frontend
   npm ci
   npm run dev
   ```

   Open `http://localhost:5173`. The page shows "Server is online" once `/health` answers.

4. Run the backend checks without Docker:

   ```bash
   cd src/backend
   uv sync
   uv run ruff check . && uv run ruff format --check .
   uv run pytest --cov
   ```

   See [docs/test/test-conventions.md](docs/test/test-conventions.md) for the test rules.

Stop everything with `docker compose down` and `npx supabase stop`.

## CI/CD

```
pull request ──► CI (lint, backend-tests, frontend-build, e2e) + Vercel preview
     │ 1 approval + all checks green
     ▼
merge into main ──► CI on main ──success──► Deploy
                                             1. supabase db push (migrations only, never seed)
                                             2. Render deploy hook ──► wait for /health to report the commit
                                             3. vercel deploy --prebuilt --prod
                                             4. smoke check: /health 200, /test/clock 404, SPA 200
```

| Workflow | Trigger | What it does |
|---|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | every pull request, push to `main` | `lint`, `backend-tests` (pytest in the API image against the local Supabase stack, coverage gate ≥ 70% lines of `app/services` + `app/domain`, NFR-13; test-clock guard, TR2), `frontend-build`, `e2e` (Playwright on Chromium, Firefox, WebKit) |
| [`preview.yml`](.github/workflows/preview.yml) | pull requests that change `src/frontend` | Vercel preview; one PR comment with the URL. **Previews call the production API**, see the rule below |
| [`deploy.yml`](.github/workflows/deploy.yml) | CI success on `main`; manual with `dry_run` | Production deployment in the order above |
| [`bootstrap.yml`](.github/workflows/bootstrap.yml) | manual | Base configuration and test accounts on production (idempotent, never deletes) |
| [`purge-test-registrations.yml`](.github/workflows/purge-test-registrations.yml) | manual, before demos and test sessions | Removes `*@test.invalid` accounts and everything they own from production (dry run by default) |

**Required checks** on `main`: `lint`, `backend-tests`, `frontend-build`, `e2e`.

### Run the CI checks locally

```bash
# all commands from the repository root
# lint
(cd src/backend && uv run ruff check . ../../scripts && uv run ruff format --check . ../../scripts)
(cd src/frontend && npm run lint && npm run typecheck)

# backend-tests (local Supabase stack running, .env written by scripts/local_env.py)
(cd src/backend && REQUIRE_DB=1 uv run --env-file ../../.env pytest --cov --cov-report=xml)
python scripts/coverage_gate.py src/backend/coverage.xml --min 70

# test-clock guard
docker build -t padminton-api src/backend && docker run -d --rm -p 8001:8000 padminton-api
python scripts/smoke_check.py --api-url http://localhost:8001 --test-clock absent --wait 30

# frontend-build and e2e (API running on :8000 via docker compose)
(cd src/frontend && npm run build && npm run e2e)
```

### Deployments by hand

```bash
gh workflow run deploy.yml -f dry_run=true                                  # read-only plan
gh workflow run deploy.yml -f dry_run=false                                 # deploy main to production
gh workflow run bootstrap.yml -f dry_run=false                              # base data + test accounts (once)
gh workflow run purge-test-registrations.yml -f dry_run=true                # list test registrations
gh workflow run purge-test-registrations.yml -f dry_run=false               # delete them before a demo
```

### Environments: production only

The team runs **one** hosted environment (production). This deviates from PA4 Table 2.5a, which planned a separate system test environment; record it in PA5 "Deviations from the design".

- **Exact-time test cases** (TC-47, TC-54, TC-64 …) use the test clock, which exists only with `APP_ENV=test`. They run in CI (`e2e` starts the API with `APP_ENV=test`) and in local test sessions:

  ```bash
  npx supabase start
  npx supabase status -o json | python scripts/local_env.py
  (cd src/backend && uv run --env-file ../../.env python -m app.cli.seed reset       --sql ../../supabase/seed.sql --scenarios ../../supabase/scenarios --confirm-test-data)
  (cd src/backend && uv run --env-file ../../.env python -m app.cli.seed accounts)
  APP_ENV=test docker compose up --build        # PowerShell: $env:APP_ENV="test"; docker compose up --build
  (cd src/frontend && npm run dev)
  ```

  `reset` refuses to run unless `DATABASE_URL` and `SUPABASE_URL` point at the local stack, so it can never wipe production.
- **PR previews call the production API and the production Supabase project.** When you try registration or any write on a preview, use e-mail addresses ending in **`@test.invalid`** (e.g. `minh-f01-1@test.invalid`). Before each demo or test session, run `purge-test-registrations.yml` to delete those accounts and their bookings, posts and requests. The 8 test accounts (`@padminton.vn`) are never deleted.

**Cold start.** The free Render services sleep after 15 minutes without traffic and need up to about 90 s to wake (NFR-09). Open `<API URL>/health` a few minutes before every test session and demo (PA4 TR6). The web page shows "Waking up the server…" meanwhile.

### Secrets and variables

Values live only in the dashboards and in GitHub (Settings → Secrets and variables → Actions). Never in the repository (PA4 TM6). Step-by-step setup: [docs/deployment/setup.md](docs/deployment/setup.md).

| Name | Kind | Set in | Used by |
|---|---|---|---|
| `VERCEL_TOKEN` | secret | repository | deploy, preview |
| `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | variable | repository | deploy, preview |
| `SUPABASE_ACCESS_TOKEN` | secret | repository | deploy |
| `SUPABASE_PROJECT_REF` | variable | environment `production` | deploy |
| `SUPABASE_DB_PASSWORD` | secret | environment `production` | deploy |
| `SUPABASE_URL` | variable | environment `production` | bootstrap, purge |
| `SUPABASE_SERVICE_ROLE_KEY` | secret | environment `production` | bootstrap, purge |
| `DATABASE_URL` | secret | environment `production` | bootstrap, purge |
| `TEST_ADMIN_PASSWORD`, `TEST_PLAYER_PASSWORD` | secret | environment `production` | bootstrap, purge |
| `RENDER_DEPLOY_HOOK_URL` | secret | environment `production` | deploy |
| `API_BASE_URL` | variable | environment `production` | deploy |
| `WEB_BASE_URL` | variable | environment `production` | deploy |

The API's runtime settings (`APP_ENV`, `SUPABASE_*`, `DATABASE_URL`, `CORS_ORIGINS`, `CORS_ORIGIN_REGEX`) are set on the Render service. The web client's `VITE_*` settings are set in the Vercel project (Production and Preview). CI needs no secret: it uses the local Supabase stack and random, masked test-account passwords.

## Workflow

- `main` is protected: every change goes through a pull request with at least 1 approval and the four required CI checks.
- Branch naming: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (e.g. `feat: add court search`, `docs: update SRS`).
- Issue titles start with the PA they belong to, e.g. `[PA1] …`.
- Never commit secrets. `.env` files are ignored by Git; `.env.example` lists the required variables.

## Weekly status reports

- File: `docs/management/weekly/W<week>/W<week>-status.docx` (two-digit week, e.g. `W03/W03-status.docx`)
- Due every Wednesday at 21:00 (UTC+7), weeks 2–10.
