# TC-67 on the local stack – 10/12/2026

PA4 test case TC-67 (NFR-01, NFR-02, NFR-06), run with `scripts/load/run_local.sh` (Locust 2.48.0). Before each of the ten runs the local data was reset and the NFR-01 data set seeded through the API (6 courts, 200 accounts, 504 bookings, 112 posts with holds, 336 join requests, 200 notifications; 1,861 requests, all 2xx). Each run: 1-minute ramp-up and 5-minute steady state; Scenario 1 (ReadUser) with 10 users, each Scenario 2 class with 5 users, one iteration every 2 s per user. P95 = nearest rank over the steady state (after 60 s); HTTP 5xx over every request of the run. Environment: [environment.txt](environment.txt); Locust reports: `*_stats.csv` (steady state, `--reset-stats`).

**Deviation from PA4.** Scenario 2 runs on the local stack instead of a separate hosted Supabase test project (production-only set-up), on a laptop much faster than the Render free instance (0.1 CPU). These figures show how the API code and the database behave under the load; they do not replace the production run of Scenario 1 (NFR-01), which is still to be done. Each Scenario 2 user also sends the `[setup]` requests of its iteration, so the API received more requests than the five measured ones alone.

**Result.** Every measured request type passed: Scenario 1 P95 54–67 ms (limit 1,000 ms, local trial only); Scenario 2 P95 40–125 ms (limit 2,000 ms). 0 failures and 0 HTTP 5xx in 21,000 load requests and 18,610 seeding requests (NFR-06 limit: 5 per 1,000).

## Results per run

#### ReadUser

Requests: 1665 in 358 s (1500 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GET /posts (M-01) | 754 | 0 | 33 | 67 | 117 | 1000 | Pass |
| GET /schedule (G-02) | 746 | 0 | 26 | 54 | 107 | 1000 | Pass |

#### SoftLockUser

Requests: 1680 in 358 s (1495 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| soft-lock request | 745 | 0 | 95 | 125 | 181 | 2000 | Pass |
| [setup] release soft lock | 750 | 0 | 25 | 33 | 76 | - | - |

#### ConfirmUser

Requests: 2520 in 358 s (2245 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| booking confirmation | 750 | 0 | 46 | 100 | 331 | 2000 | Pass |
| [setup] cancellation | 750 | 0 | 28 | 73 | 256 | - | - |
| [setup] soft-lock request | 745 | 0 | 92 | 150 | 609 | - | - |

#### CancelUser

Requests: 2520 in 358 s (2243 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cancellation | 750 | 0 | 28 | 40 | 79 | 2000 | Pass |
| [setup] booking confirmation | 748 | 0 | 52 | 90 | 144 | - | - |
| [setup] soft-lock request | 745 | 0 | 86 | 118 | 182 | - | - |

#### PostUser

Requests: 3360 in 358 s (2995 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recruitment post with hold | 745 | 0 | 91 | 112 | 193 | 2000 | Pass |
| [setup] cancellation | 750 | 0 | 35 | 50 | 153 | - | - |
| [setup] hold quote | 750 | 0 | 27 | 40 | 114 | - | - |
| [setup] hold-to-booking conversion | 750 | 0 | 79 | 93 | 118 | - | - |

#### EditUser

Requests: 845 in 358 s (745 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recruitment post edit | 745 | 0 | 77 | 91 | 146 | 2000 | Pass |

#### JoinUser

Requests: 840 in 358 s (747 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| join-request submission | 747 | 0 | 73 | 102 | 126 | 2000 | Pass |

#### DecisionUser

Requests: 1690 in 358 s (1499 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| join-request decision | 750 | 0 | 33 | 94 | 114 | 2000 | Pass |
| [setup] join-request submission | 749 | 0 | 90 | 122 | 136 | - | - |

#### ExternalUser

Requests: 2520 in 358 s (2245 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| external booking entry | 750 | 0 | 43 | 85 | 177 | 2000 | Pass |
| [setup] cancellation | 750 | 0 | 29 | 44 | 88 | - | - |
| [setup] external soft-lock request | 745 | 0 | 96 | 140 | 172 | - | - |

#### ConvertUser

Requests: 3360 in 358 s (2995 after the 60 s ramp-up). HTTP 5xx: 0 (0.00 per 1,000 requests; limit 5).

| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hold-to-booking conversion | 750 | 0 | 81 | 101 | 158 | 2000 | Pass |
| [setup] cancellation | 750 | 0 | 33 | 43 | 129 | - | - |
| [setup] hold quote | 750 | 0 | 26 | 38 | 74 | - | - |
| [setup] recruitment post with hold | 745 | 0 | 103 | 136 | 333 | - | - |
