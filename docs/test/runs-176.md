# System and acceptance runs of #176 – status and plan

Owner: Minh · Issue: #176 · Last updated: 12/12/2026 · Build under test: `2afa226` (main)

#176 covers the system and acceptance runs of F03, F04, F05, F07, F08 and F10, the load test TC-67, defect coordination, retest and regression (PA4 Table 2.8b; cross-testing rule: Minh does not run F01, F02, F06 or F09). Results go into [test-report.md](test-report.md) (Table 3) with evidence in [screenshots/](screenshots/).

**Dates (W10 status report):** first round of system and acceptance runs by 14/12; defect fixes by 17/12; all test runs by 19/12; PA5 submitted on 22/12 (deadline 23/12).

## How the runs are done

1. **Environment.** There is no hosted test environment (production only, root README). Cases with exact server times run on the **local stack with `APP_ENV=test`**, which enables the test clock (`PUT /test/clock`).
2. **Data.** Each case starts from `seed reset` with the base configuration and, if needed, one scenario folder of [supabase/scenarios/](../../supabase/scenarios/README.md). Test date D = the session date + 7 days (printed by the reset).
3. **Steps.** Follow the test case in [test-cases.md](test-cases.md): the browser steps with the test accounts of Table 2.5c, and the "send the request directly to the API" steps with [scripts/tc_api.py](../../scripts/tc_api.py) (`--as playerb PUT booking-attempts/new '{...}'`, `clock 2026-12-17T10:30:00`).
4. **Scripted runs.** The cases already run are scripted in [src/frontend/e2e-system/](../../src/frontend/e2e-system/README.md) (`npm run test:system`). They reset the data, set the clock, follow the steps, check the database, take the screenshots and log every HTTP code and row for the "Actual result" column. They are reused for regression.
5. **Recording.** Fill the row of the case in `test-report.md` (actual result, status, environment: local, test clock, build SHA, browser and version, viewport) and update Table 1.
6. **Failures.** Open an issue with the bug template (`.github/ISSUE_TEMPLATE/bug_report.md`), assign the feature owner, retest after the fix (PA4 Section 2.7).

## Progress

Automated evidence = the integration or e2e tests that check the same acceptance criteria (they run in CI on every pull request).

| TC | Feature | Priority | Status | Run | Scenario / clock | Automated evidence |
|---|---|---|---|---|---|---|
| TC-40 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | `tc-40-41`, 10:30 | `test_booking_api::test_ac12_own_or_other_recruitment_hold_blocks_f03` |
| TC-41 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | `tc-40-41`, 10:30 | as TC-40 |
| TC-42 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | `tc-42`, 10:30 | `test_ac11_invalid_interval`, `test_ac11_confirmed_booking_blocks_overlap_but_allows_adjacent_slot` |
| TC-43 | F03 | Medium | **Pass** 10/12 | `f03.spec.ts` | base, 10:00 | — |
| TC-44 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | base, 10:00 | `test_ac11_recheck_suspension_and_price_without_consuming_lock` |
| TC-45 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | base, 10:00 | `test_ac14_owner_operation_and_release` |
| TC-46 | F03/F05 | High | **Pass** 10/12 | `f03.spec.ts` | base, 10:00 | `test_facility_api::test_ac24_web_and_external_compete_for_one_booking` |
| TC-74 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | base, 10:00 | `test_ac09_quote_and_atomic_conversion`, e2e `uc05-booking` |
| TC-85 | F03 | High | **Pass** 10/12 | `f03.spec.ts` | `tc-85`, 10:00 | `test_ac11_…allows_adjacent_slot`, `test_schema` |
| TC-47 | F04 | High | **Pass** 10/12 | `f04.spec.ts` | `f04-cancellation`, 12:00:01 | `test_booking_cancellation::test_ac16_late_or_unauthorized_request_preserves_booking` |
| TC-48 | F04 | High | **Pass** 10/12 | `f04.spec.ts` | `f04-cancellation`, 11:59:59 | as TC-47 |
| TC-49 | F04 | High | **Pass** 10/12 | `f04.spec.ts` | `tc-49`, 10:30 | `test_ac17_linked_booking_closes_post_and_invalidates_only_pending` |
| TC-75 | F04 | High | **Pass** 10/12 | `f04.spec.ts` | `f04-cancellation`, 12:00:00 | `test_ac15_cancel_at_deadline_then_replay_after_it`, e2e `uc06`, `uc17` |
| TC-50 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | `tc-50`, 10:00 | `test_ac11_recheck_suspension…`, `test_ac19…`, `test_ac20…` |
| TC-51 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | `tc-51` + soft lock in the run, 10:30 | `test_facility_api::test_ac23_no_override_or_player_access` |
| TC-52 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | `f05-external`, 10:00 | `test_ac21_schedule_filter_and_current_web_contact`, access matrix (TC-09) |
| TC-53 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | `f05-external`, E1 canceled at 11:00 | `test_ac22_and_ac25_external_quote_audit_privacy_and_cancellation` |
| TC-76 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | base (local only: adds Court 5), 10:00 | `test_ac18_save_court_hours_and_prices` |
| TC-82 | F05 | Medium | **Pass** 10/12 | `f05.spec.ts` | `tc-82` + soft lock in the run, 10:00 | `test_ac21…` |
| TC-83 | F05 | Medium | **Pass** 10/12 | `f05.spec.ts` | `f05-external`, 11:00 | `test_ac21…`, `test_ac22_and_ac25…` |
| TC-87 | F05 | High | **Pass** 10/12 | `f05.spec.ts` | base, 10:00 then 10:14:59 | `test_ac22_and_ac25…`, e2e `uc17` |
| TC-78 | F07 | Medium | **Pass** 10/12 | `f07.spec.ts` | `uc-09`, 10:00 | `test_board_api::test_ac35…` (tagged TC-78), e2e `uc09` |
| TC-58 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-58`, 10:30 | `test_join_requests_api::test_ac38_invalid_inputs_leave_no_request` |
| TC-59 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-59`, 10:30 | `test_ac38_submission_boundaries_duplicates_and_reapplication` |
| TC-60 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-60`, 10:30 | `test_ac43_unfitting_group_stays_pending…` |
| TC-61 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-61`, 10:30; 1 UI + 10 parallel API repetitions, reset before each (TR1) | `test_ac40_two_transactions_compete_for_last_place` |
| TC-62 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-62`, 11:00, 13:00, 18:59:59 / 19:00:00 / 19:00:01 | `test_ac42_contact_only_to_the_pair_until_start_including_closed` |
| TC-79 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `f08-post`, 10:00 | `test_ac37…`, e2e `uc10-uc11` |
| TC-80 | F08 | High | **Pass** 10/12 | `f08.spec.ts` | `tc-80`, 11:00 | `test_ac39_and_ac44…`, `test_ac42…` |
| TC-81 | F08 | Medium | **Pass** 10/12 | `f08.spec.ts` | `tc-80`, 11:00 | `test_ac38_submission_boundaries…` (a rejection keeps r = 2), `test_notifications_api::test_ac49…`; no e2e test rejects a request |
| TC-90 (AC-49) | F10 | Could | **Pass** 12/12 | `f10.spec.ts` | `tc-90`, 11:00 / 11:05 / 11:10 | `test_notifications_api::test_ac49…`, e2e `uc16` |
| TC-91 (AC-50) | F10 | Could | **Pass** 12/12 | `f10.spec.ts` | `tc-91`, 12:15, 12:29:59 / 12:30:00 / 12:30:01, 12:59:59 / 13:00:00 | `test_notifications_api::test_ac50…` |
| TC-67 | Load | High | **Local part done** 10/12 (Scenario 2: 9/9 P95 ≤ 2.0 s; Scenario 1 trial); production Scenario 1 on 15/12, 20:00-21:30 (6 courts) | `scripts/load/run_local.sh` | NFR-01 data set, real clock | — |

## Next steps, in order

1. ~~F05~~ done on 10/12: 8 of 8 passed (`f05.spec.ts`, scenario folders `tc-50`, `tc-51`, `tc-82`, `f05-external`). TC-51 to TC-53, TC-76, TC-82, TC-83 and TC-87 have no 4.2 specification: their steps and expected results follow the acceptance criteria named in Table 4.1 (PA2 Section 5.4); ask Loan to confirm them (PA4 Table 2.8b).
2. ~~F08~~ done on 10/12: 8 of 8 passed (`f08.spec.ts`, scenario folders `f08-post`, `tc-58` to `tc-62`, `tc-80`). Only TC-61 and TC-80 have a 4.2 specification; the other six follow AC-06, AC-37, AC-38, AC-41, AC-42 and AC-43: ask Loan to confirm them.
3. ~~F07~~ done on 10/12: TC-78 passed (`f07.spec.ts`, scenario `uc-09`); no 4.2 specification, so it follows AC-35a and AC-35b.
4. ~~F10~~ run on 10/12 and again on 12/12 on `99682d6` (main after PR #231), the run recorded in the report: TC-90 and TC-91 passed (`f10.spec.ts`, scenarios `tc-90`, `tc-91`; specifications 4.2.21 and 4.2.22 and the FR-50–FR-52 rows of the traceability matrix added to test-cases.md). The IDs were agreed in PR #231 (Linh, 11/12).
5. **TC-67**: the local part is done on 10/12 ([summary](load/tc-67-local-2026-12-10/summary.md); scripts in [scripts/load/](../../scripts/load/README.md)). To do: Scenario 1 on production, only after the team agrees and Phúc is told (TR8). Prepared on 10/12: the runbook in [scripts/load/README.md](../../scripts/load/README.md) and `nfr01_data.py` options `--web-only` (the purge only removes what @test.invalid accounts own, so external bookings of the administrators would stay), `--courts 4|6`, `--allow-remote`, a stop when load001 already exists, `suspend-extra-courts`, an administrator-schedule `report` for before/after counts, and patient retries on Supabase Auth rate limits (HTTP 429, checked with a fake server). Rehearsed on the local stack: option (b) `--courts 4 --web-only` seed (504 web bookings, 112 holds, 336 requests, 504 notifications), Locust ReadUser 2 minutes (P95 57 / 76 ms), purge dry run and apply (200 users, 616 claims, 504 bookings, 112 posts, 336 requests, 504 notifications), and the counts after the purge equal the counts before; option (a) `--courts 6 --web-only`, purge, `suspend-extra-courts` (twice: idempotent): only Courts 5 and 6 remain, suspended. Decided on 12/12 (Linh, Phúc, Minh): option (a), 6 courts with `--web-only`, on 15/12/2026 from 20:00 to 21:30; Phúc deletes Courts 5 and 6 with SQL after the purge (fallback: suspend them); record the build SHA; run again only if a later fix touches the schedule or board endpoints or the database. Deviation for PA5 Section 2.5 (Loan): 504 notifications instead of 200. Original plan: a script that generates the NFR-01 data set (6 courts, 14 days, 200 accounts `@test.invalid`, 504 bookings, 112 posts with holds, 336 requests, 200 notifications) through the API; a Locust file with Scenario 1 (10 users, schedule and board, P95 ≤ 1.0 s, production) and Scenario 2 (5 users per write type, P95 ≤ 2.0 s, local stack, a deviation from the PA4 "test project"); remove the data afterwards (purge for `@test.invalid`, suspend or delete the extra courts). Tell Phúc before seeding production (TR8) and measure the round-trip time first (TR9).
6. Record every result, open defects, coordinate fixes, retest; final regression on the frozen build on 18–19/12 (`npm run test:system`, the CI suite and the affected cases).

## Observations (not defects)

- With the test clock frozen exactly at a cancellation deadline (for example 10:00 for a 16:00 booking), P-03 shows "Khung giờ này đã qua hạn hủy trên web": the page adds the browser time elapsed since loading to the server time. The server still accepts the cancellation at the deadline (BR-06). This only happens with a frozen clock.
- P-04 offers "Hủy" on every upcoming Confirmed booking; after the deadline the dialog rechecks with the server and says the booking cannot be canceled, and the API rejects the request (TC-47).

- A-05 grid (TC-82): a one-hour cell cuts the name to two letters ("Ng…"); the records table under the grid shows every name in full (AC-21a). Cosmetic, not a defect.
- A-05 "Thêm lịch đặt" (TC-50, TC-51): a Suspended court is disabled in the court list and occupied starts are not offered, so the UI prevents the request instead of showing a rejection; the API rejects the same requests (HTTP 422 `court_suspended`, HTTP 409 `interval_taken`).
- A guest who opens /admin/schedule gets the log-in form on the same URL, with no schedule data (TC-53).
- Notifications (TC-90): another player who opens someone else's notification gets HTTP 404, not 403, because the query only looks at the caller's own notifications; nothing is revealed or changed. Converting a hold (TC-91) records the host's `booking_confirmed` notification, as every web booking does (FR-50).
- M-04 (TC-60): a group larger than the places left cannot be approved in the UI ("Duyệt" is disabled with "Nhóm cần 2 chỗ, còn 1 chỗ."); the API rejects the same approval with HTTP 409 `insufficient_places`.
- M-02 (TC-59): the host, a player with a Pending request and a rejected player see no request form; the API rejects their requests with HTTP 403 or 409.

## Checks that the scripts catch defects

- F10 on 10/12: run three times with the same result; negative controls fail as expected (Player C opening B's notification expected to succeed: HTTP 404; a warning expected at 12:29:59: none). The "no warning" checks wait for the page's own hold-warnings response before looking at the page. The whole system suite (F03, F04, F05, F07, F08, F10) passed: 32 of 32, on 10/12 and again on 12/12 on `99682d6`.
- TC-67 on 10/12: Locust's own P95 per request (`*_stats.csv`) matches `summary.py` within a few milliseconds (Locust rounds its percentiles). The EditUser run printed a Locust "I/O operation on closed file" traceback from its CSV writer at shutdown; its statistics are complete, so it is a Locust message, not a defect.
- F07 negative control on 10/12: TC-78 expecting B → C → A → D for "sớm nhất trước" fails. The run was repeated twice with the same result.
- F08 negative controls on 10/12 (temporary copy, deleted afterwards): TC-80 approving R2 (1 person) instead of R1 fails (no "Đã duyệt nhóm của Le Minh Khoa."); TC-62 expecting no phone number at 18:59:59 fails (the API still returns both numbers). TC-61 winners varied between Player C and Player D across runs (6/5, 8/3, 5/6), so the two approvals really ran concurrently (TR1). Each F08 run was repeated twice with the same result.
- `playwright.system.config.ts` sets `actionTimeout: 15_000`, so a wrong selector fails the step in 15 s instead of waiting for the 5-minute test timeout.
- F05 negative controls on 10/12 (temporary copy of the spec, deleted afterwards): TC-50 with the booking request sent to the active Court 2 fails (HTTP 200 instead of 422); TC-87 confirmed at 10:15:00 instead of 10:14:59 fails (no booking is created). Each F05 run was repeated twice with the same result.

## Related open items

- **TC-32** (Linh): rerun after #230; a 201-character message is now refused with "Lời nhắn tối đa 200 ký tự."
- **test-report.md** defects table: #225 is closed, fixed in #229.
- **#181** (PA5 2.3 and 4.2) and **#186** (2.4 static analysis, 3.3 defect list), Minh; the AI usage log of PA5 (`docs/ai-usage/ai-usage-minh.md`).
