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

## Production (Scenario 1 only, not run yet)

Only with the team's approval and after telling Phúc (PA4 TR8): wake the API (`/health`),
measure the round trip (TR9), seed with `nfr01_data.py seed --api <production API>`, run
`ReadUser` with 10 users for 6 minutes, then run the purge workflow for `@test.invalid` and
suspend Courts 5 and 6. Holds expire 48 hours after seeding, so run Locust soon after seeding.
