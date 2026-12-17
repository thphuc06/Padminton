# TC-67 Scenario 1 on production – 16/12/2026

PA4 test case TC-67, Scenario 1 (NFR-01), with the NFR-06 server-error count. Run by Minh with the
runbook in [scripts/load/README.md](../../../../scripts/load/README.md), as decided on 12/12 (6 courts,
web bookings only), moved from 15/12 to 16/12. Build under test: `99682d6` (`/health`, last deploy of
`main`). Environment and round trips: [environment.txt](environment.txt).

**Result: Pass.** P95 of the court schedule 773 ms and of the recruitment board 783 ms (limit
1,000 ms); 0 failures and 0 HTTP 5xx in 1,645 requests.

## Data set

Seeded through the production API from 22:18 to 22:26 ([seed.txt](seed.txt)): Courts 5 and 6 added,
200 `@test.invalid` accounts, 504 web bookings (6 per court and day over 17/12–30/12), 112 posts with
holds, 336 Pending join requests and 504 notifications; 1,861 API calls, all 2xx. Supabase Auth
rate-limited (HTTP 429) the log-ins of 97 of the 200 accounts (load035–load198); the script
waited and retried, and every log-in succeeded.

Deviation from PA4 Table 2.5d: 504 notifications instead of 200, because every booking is a web
booking of a load account, so that the purge workflow removes all of them. Scenario 1 does not read
notifications.

## Run

10 users, each sending one request every 2 s to `GET /schedule` (one court and day) or `GET /posts`
(random filters and sorting); 1-minute ramp-up and 5-minute steady state, from 22:26 to 22:32. P95 by
`scripts/load/summary.py` over the steady state (nearest rank); Locust's own statistics are in
[ReadUser_stats.csv](ReadUser_stats.csv) (770 / 780 ms).

| Request | Count (steady state) | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GET /schedule (G-02) | 726 | 0 | 391 | 773 | 1387 | 1000 | Pass |
| GET /posts (M-01) | 754 | 0 | 544 | 783 | 1475 | 1000 | Pass |

The round trip from the client to `/health` was 0.18–0.32 s (median 0.25 s), and it is part
of these figures. The margin to the limit is about 220 ms on the Render free instance (0.1 CPU).

## Clean-up (TR8)

- Before the session, the purge workflow removed 5 `@test.invalid` accounts left from earlier test
  sessions, with their 6 bookings ([run 49830174270](https://github.com/thphuc06/Padminton/actions/runs/49830174270)),
  so the counts before the run ([before.txt](before.txt)) had no test data.
- After the run, the purge workflow deleted exactly what its dry run reported
  ([run 49834306700](https://github.com/thphuc06/Padminton/actions/runs/49834306700),
  [run 49834467479](https://github.com/thphuc06/Padminton/actions/runs/49834467479)): 200 accounts,
  616 court claims, 504 bookings, 504 soft locks, 112 posts, 336 join requests and 504 notifications.
- Courts 5 and 6, with no court claim left, were deleted with SQL by the project owner.
- [after.txt](after.txt) is identical to [before.txt](before.txt): 4 courts, 952 available slots
  over the 14 days, no booking, hold or post.
