# TC-67 load test (NFR-01, NFR-02, NFR-06)

Scripts for PA4 test case TC-67 (test-cases.md, Section 4.2.14) with Locust 2.48.0, run through
`uvx`, so Locust is not a dependency of the project.

| File | Purpose |
|---|---|
| `nfr01_data.py` | Seeds the NFR-01 data set **through the API** and writes a manifest (no secrets); `report` shows what the API returns |
| `locustfile.py` | Scenario 1 (`ReadUser`) and the nine request types of Scenario 2 (one class each) |
| `summary.py` | P50, P95 and maximum per request in the steady state, failures, HTTP 5xx per 1,000 requests |
| `run_local.sh` | Runs every class on the local stack: reset, seed, 1-minute ramp-up and 5-minute steady state |

## Data set (PA4 Table 2.5d)

6 courts (Courts 5 and 6 are added) over the next 14 days, 200 accounts `load001` to
`load200@test.invalid`, 504 bookings (6 per court and day: 200 web bookings by players and 304
external bookings by the administrators), 112 posts with holds (8 per day, two per host because
L = 2), 336 Pending join requests (3 per post) and 200 notifications. A web booking records one
notification (F10 trigger) and an external booking none, which is why the bookings are split
200 / 304. The other hours stay free: the virtual users work there.

## Scenarios

- **Scenario 1 (NFR-01)**: 10 users, each sending one request every 2 s to the court schedule
  (`GET /schedule`, one court and day) or the board (`GET /posts` with random filters and
  sorting). Limit: P95 ≤ 1,000 ms.
- **Scenario 2 (NFR-02)**: one run per request type with 5 users, after a data reset. Each user
  has its own free interval (or posts) and starts one iteration every 2 s. An iteration sends
  the measured request once, plus `[setup]` requests that prepare it or undo it, so the same
  interval is free again for the next iteration and the hold limit L = 2 is never reached:

  | Class | Measured request | Iteration |
  |---|---|---|
  | `SoftLockUser` | soft-lock request | lock → release |
  | `ConfirmUser` | booking confirmation | lock → confirm → cancel |
  | `CancelUser` | cancellation | lock → confirm → cancel |
  | `PostUser` | recruitment post with hold | post → convert the hold → cancel the booking |
  | `EditUser` | recruitment post edit | edit the description of the user's own post |
  | `JoinUser` | join-request submission | a new (player, post) pair of the data set |
  | `DecisionUser` | join-request decision | a player requests one of the host's two posts (a = 30) → approve, then reject once one place is left |
  | `ExternalUser` | external booking entry | administrator lock → confirm → cancel |
  | `ConvertUser` | hold-to-booking conversion | post → convert → cancel the booking |

  Limit: P95 ≤ 2,000 ms for every measured request. `[setup]` requests are reported but not judged.

The P95 is computed by `summary.py` from the per-request log, in the steady state only (after
the 60-second ramp-up), with the nearest-rank method. The HTTP 5xx count covers every request of
the run (NFR-06: at most 5 per 1,000). Locust's own CSV and HTML reports (`--reset-stats`, so
also steady state) are kept next to it.

## Run on the local stack

From the repository root, with Docker Desktop, the local Supabase stack, the API
(`docker compose up`) and the `.env` of the local stack:

```bash
scripts/load/run_local.sh <output folder>                 # all ten classes, about 70 minutes
scripts/load/run_local.sh <output folder> ConvertUser     # one class
DURATION=30s scripts/load/run_local.sh <output folder>    # a short trial of the scripts
```

The local stack replaces the "separate Supabase test project" of NFR-02 (production-only set-up,
root README). Its results show the behaviour of the API code and the database under the load,
on a stronger machine than the Render free instance; record this deviation in PA5 Section 2.5.

## Production run of Scenario 1 (NFR-01) – runbook

**Run on 16/12/2026 from 22:14 to 22:44 (moved from 15/12), including the purges before and after; Courts 5 and 6 deleted by the project owner (Minh), Pass:** see `docs/test/load/tc-67-production-2026-12-16/summary.md`.

**Decision (12/12/2026, Linh, Phúc and Minh):** 6 courts (`--courts 6`, as NFR-01 and PA4
Table 2.5d state), web bookings only (`--web-only`), on **15/12/2026 from 20:00 to 21:30**, a time
when nobody tests on production, before Phúc's smoke check (18/12) and the video (20/12). Code is
frozen; record the production build SHA. Run Scenario 1 again only if a fix merged after 15/12
changes the schedule or board endpoints, or the database schema or indexes.

Rehearsed on the local stack on 10/12/2026 with both court options (seed, Locust, purge,
before/after comparison): see `docs/test/runs-176.md`.

- `--courts 6` adds Courts 5 and 6. After the purge they have no court claim left, so **Phúc
  deletes them with SQL the same evening**; if that cannot be done in time, suspend them
  (`suspend-extra-courts`) so they only show as "Tạm ngưng".
- `--web-only`: every booking belongs to a load account, so the purge deletes all of them.
  External bookings would belong to the administrators and stay. The data set then has 504
  notifications instead of 200 (deviation for PA5 Section 2.5); Scenario 1 does not read them.
- `--courts 4` (no extra court, 9 bookings per court and day) stays available but was not chosen.

**Environment file.** Create `.env.production-load` at the repository root (ignored by git
through `.env.*`) with `SUPABASE_URL` and `SUPABASE_ANON_KEY` of the production project (the
public values of the web app) and `TEST_PLAYER_PASSWORD` / `TEST_ADMIN_PASSWORD` of the test
accounts. No service-role key is needed. The load accounts get `TEST_PLAYER_PASSWORD`.

**Steps** (`API` = the production API URL; from `src/backend`, `P="uv run --env-file ../../.env.production-load python ../../scripts/load/nfr01_data.py"`):

| # | Step | Command / where | Check |
|---|---|---|---|
| 0 | The day before (14/12): remind the group of the 20:00-21:30 slot on 15/12; Phúc checks the Supabase and Render usage (TR7) | Discord | No other test session at that time |
| 1 | Wake the API (TR6) | `curl -s $API/health` until HTTP 200 (cold start up to about 90 s) | `{"status":"ok",...}` |
| 2 | Round trip (TR9) | `for i in $(seq 10); do curl -s -o /dev/null -w '%{time_total}\n' $API/health; done` | Record the values and the client location |
| 3 | Counts before (TR8) and build | `$P report --api $API > before.txt`; record the SHA of the last Deploy run on `main` (`gh run list --workflow deploy.yml --branch main --limit 1`) | Saved; 4 courts |
| 4 | Seed | `$P seed --api $API --allow-remote --web-only --courts 6 --manifest prod.json` | About 1,860 calls, all 2xx; 15-45 min (Render 0.1 CPU; Supabase Auth may rate-limit the 200 log-ins, the script waits and retries). If it stops, purge (step 7) and start again |
| 5 | Wake again, then run Locust within the hour (holds expire) | From the root: `NFR01_MANIFEST=src/backend/prod.json LOAD_LOG=out/ReadUser-requests.csv uvx --from locust==2.48.0 locust -f scripts/load/locustfile.py --headless --host $API -u 10 -r 0.1667 -t 6m --reset-stats --csv out/ReadUser --html out/ReadUser.html --only-summary ReadUser` (with `SUPABASE_URL`, `SUPABASE_ANON_KEY` and the passwords exported) | 6 minutes |
| 6 | Result | `python scripts/load/summary.py --ramp 60 --limit "GET /schedule (G-02)=1000" --limit "GET /posts (M-01)=1000" out/ReadUser-requests.csv` | P95 of both ≤ 1,000 ms; failures and 5xx |
| 7 | Purge | GitHub → Actions → "Purge test registrations" → Run workflow with `dry_run` ticked, check the counts (200 users, 616 claims, 504 bookings, 112 posts, 336 requests, 504 notifications), then run it again with `dry_run` unticked | Deleted counts as in the dry run |
| 8 | Remove Courts 5 and 6 (Phúc) | Phúc deletes the two courts with SQL in the Supabase SQL editor, after checking that no court claim refers to them; fallback: `$P suspend-extra-courts --api $API --allow-remote` | Courts 5 and 6 gone (or "Court 5 suspended", "Court 6 suspended") |
| 9 | Counts after (TR8) | `$P report --api $API > after.txt`; `diff before.txt after.txt` | Identical to before.txt (if the courts were only suspended: Courts 5 and 6 listed as suspended, their slots unavailable) |
| 10 | NFR-06 | Render → Logs for the session window: count the HTTP 5xx lines | At most 5 per 1,000 requests |
| 11 | Record | `docs/test/load/tc-67-production-<date>/` (summary, `*_stats.csv`, environment with the RTT), TC-67 row of `test-report.md` | |

If the P95 is above 1,000 ms, it is a real result, not a script problem: repeat steps 1-6 once
from another network (TR9), purge after each run, and record both runs.
