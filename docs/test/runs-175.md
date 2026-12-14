# Test runs of #175 – status and plan

Owner: Phúc · Reviewer: Linh · Issue: #175 · Last updated: 14/12/2026 · Build under test: `99682d6` (main)

#175 covers:
- the unit and integration cases TC-01–TC-13 (automated, run in CI on every pull request);
- the system and acceptance runs of F01, F02, F06 and F09 (cross-testing rule: Phúc does not run F07, Phúc's own feature);
- the cold-start and password tests TC-68 (NFR-09) and TC-69 (NFR-10).

Results go into [test-report.md](test-report.md) (Table 3), with evidence in [screenshots/](screenshots/). The runs follow the procedure of [runs-176.md](runs-176.md#how-the-runs-are-done): local stack with `APP_ENV=test` and the test clock, scenario data, Playwright scripts in `src/frontend/e2e-system/`.

## Unit and integration cases (TC-01–TC-13)

Run with `REQUIRE_DB=1` against the local Supabase stack (`cd src/backend && uv run --env-file ../../.env pytest`), and by the `backend-tests` job in CI.

[test_pa4_cases.py](../../src/backend/tests/integration/test_pa4_cases.py) implements TC-01, TC-02, TC-06, TC-07 and TC-09 exactly as specified in Section 4.2. Before it, those cases were covered only in part: for example, TC-07 sent 50 direct-booking requests once, instead of the specified mix repeated 10 times.

| TC | Tests | What they check |
|---|---|---|
| TC-01 | `test_pa4_cases::test_tc01_time_based_rules_switch_at_their_exact_boundaries` (9 runs) | Runs 1–6 of 4.2.1 and the repeats at boundary + 1 s: cancellation at 12:00:00 / 12:00:01 / 12:00:02, hold at 12:59:59 / 13:00:00 / 13:00:01, soft lock at 10:14:59 / 10:15:00 / 10:15:01. Each run checks the schedule, the API responses and `court_claims` / `bookings`. |
| TC-02 | `test_pa4_cases::test_tc02_soft_lock_expiry_ignores_rereads_and_client_time`, `test_booking_api::test_ac13_expiry_at_boundary_and_no_extension` | The schedule is read again at 10:05, and the same operation is sent with a `Date` header and `X-Client-Time` of 12:00. The expiry stays 10:15:00 in the response and in the database, and the slot is free at 10:15:00. |
| TC-03 | `test_booking_cancellation::test_ac15_cancel_at_deadline_then_replay_after_it` (web, telephone, counter, other) | Canceled at 12:00:00, repeated at 12:00:01: same response, and `canceled_at` / `canceled_by` unchanged. |
| TC-04 | `unit/test_recruitment_rules::test_ac26_*` (3 tests) | Deadline = min(creation + 48 h, start − 6 h) on D, D + 2, D + 3. |
| TC-05 | `unit/test_recruitment_rules::test_ac27_the_hold_window_must_be_at_least_hmin`, `test_posts_api::test_ac27_the_hold_window_boundary` | 12:30:00 accepted, 12:30:01 rejected for a 19:00 session. |
| TC-06 | `test_pa4_cases::test_tc06_quote_crosses_both_peak_boundaries_and_ignores_headcount` (6 cases), `unit/test_schedule_rules::test_peak_price_applies_from_17_00_to_21_00` | 16:00–18:00 = 270,000; 20:00–22:00 = 270,000; 16:00–22:00 = 840,000. Booked with headcount 1 and 9 at the same total. |
| TC-07 | `test_pa4_cases::test_tc07_exactly_one_of_fifty_mixed_claim_requests_wins` (10 repetitions), `test_booking_api::test_nfr08_exactly_one_of_fifty_parallel_requests_commits` | 40 direct-booking starts, 6 posts with holds and 4 external-booking starts (Admin 1 and Admin 2), released together by a barrier. Each repetition gives one 2xx, 49 × HTTP 409 and no 5xx. Exactly one active claim remains, owned by the winner and of the winner's kind; the overlap self-join returns 0 rows; a post exists only if a post won. |
| TC-08 | `test_booking_cancellation::test_nfr08_parallel_admin_cancellations_record_one_result` | 12 concurrent cancellations by 2 administrators get the same result, and exactly one cancellation is recorded. |
| TC-09 | `test_pa4_cases::test_tc09_access_control_matrix` (75 cells), `test_tc09_row_14_court_status_follows_the_price_row`, `test_tc09_every_protected_endpoint_is_in_the_matrix_and_rejects_guests`, `test_hold_conversion_api::test_tc09_only_the_host_converts` | 75/75 cells match the matrix in 4.2.3 (100%). A 401 or 403 changes none of the watched tables and returns no contact or customer data. Operation 15 returns no e-mail, phone number or customer name to any caller. Every OpenAPI endpoint is classified, and every protected one returns 401 to a guest. |
| TC-10 | `test_error_format::test_missing_and_forged_tokens_get_401_in_the_shared_format`, `test_error_format::test_role_comes_from_the_profile_and_admin_routes_reject_players`, `unit/test_token_adapter::test_invalid_tokens_are_rejected`, `test_role_inside_the_token_is_ignored`, `test_accounts_api::test_role_cannot_be_changed_through_the_profile` | Missing, expired and forged tokens get 401. A role in the token or in a profile update is ignored (ADR-002). |
| TC-11 | `test_posts_api::test_nfr03_images_up_to_5_mb_are_accepted`, `unit/test_recruitment_rules::test_an_image_one_byte_over_5_mb_is_too_large` | 5,242,879 and 5,242,880 bytes accepted; 5,242,881 bytes rejected with HTTP 413. |
| TC-12 | `test_posts_api::test_nfr03_invalid_images_are_rejected_before_storage`, `test_nfr03_a_fourth_image_is_rejected_before_storage`, `test_images_go_to_supabase_storage_and_rejected_files_never_do` | GIF, WebP and PDF files and a fourth image are rejected, and nothing reaches storage. |
| TC-13 | `scripts/coverage_gate.py`; CI steps "Test-clock guard (TR2)" and "Run pytest with coverage"; `test_health_and_test_clock::test_test_clock_is_not_registered_outside_test`; branch protection of `main` | `main` needs 1 approval and the 4 checks `lint`, `backend-tests`, `frontend-build` and `e2e`; the branch must be up to date; the rules apply to administrators; force pushes are blocked (read with `gh api`, 14/12). CI fails when a test fails: run 47972016096 on 08/12, defect #225. The gate fails below the minimum: `--min 100` on 98.8% exits 1. The production configuration has no `/test/clock` (404, and not in OpenAPI). |

**Checks that the tests catch defects (14/12, on a temporary copy, deleted afterwards).** These changes fail the tests as expected:
- TC-01 Run 3 moved to 13:00 while still expecting the hold;
- TC-06 expecting 150,000 for the 21:00 slot;
- TC-09 Player B allowed to cancel W1, or to read R2;
- an endpoint removed from the TC-09 inventory.

The full suite passes: 729 tests, line coverage 98.8%.

## System and acceptance cases

| TC | Feature | Priority | Status | Run | Scenario / clock |
|---|---|---|---|---|---|
| TC-70 | F01 | High | **Pass** 14/12 | `f01.spec.ts` | base |
| TC-71 | F01 | High | **Pass** 14/12 | `f01.spec.ts` | base |
| TC-72 | F01 | Medium | **Pass** 14/12 | `f01.spec.ts` | base |
| TC-84 | F01 | Medium | **Pass** 14/12 | `f01.spec.ts` | base; Player A's phone set back afterwards |
| TC-73 | F02 | High | **Pass** 14/12 | `f02.spec.ts` | `tc-73`; soft lock issued at 10:25, clock 10:30 |
| TC-54 | F06 | High | **Pass** 14/12 | `f06.spec.ts` | `tc-54`; 12:59:59 / 13:00:00 |
| TC-55 | F06 | High | **Pass** 14/12 | `f06.spec.ts` | `tc-55`; 10:30 |
| TC-56 | F06 | High | **Pass** 14/12 | `f06.spec.ts` | `f09-hold`; 10:30, then 13:00 |
| TC-57 | F06 | Medium | **Pass** 14/12 | `f06.spec.ts` | `tc-54`; 10:30 |
| TC-77 | F06 | High | **Pass** 14/12 | `f06.spec.ts` | base; 10:00 |
| TC-88 | F06 | High | **Pass** 14/12 | `f06.spec.ts` | `tc-88`; 10:30 |
| TC-63 | F09 | High | **Pass** 14/12 | `f09.spec.ts` | `f09-hold`; 10:30 |
| TC-64 | F09 | High | **Pass** 14/12 | `f09.spec.ts` | `f09-hold`; 12:59 → 13:00, then 10:30 |
| TC-65 | F09 | Medium | **Pass** 14/12 | `f09.spec.ts` | `f09-hold`; 10:30 |
| TC-66 | F09 | High | **Pass** 14/12 | `f09.spec.ts` | `f09-hold`; 10:30 |
| TC-86 | F09 | High | **Pass** 14/12 | `f09.spec.ts` | `f09-hold`; 11:00 |
| TC-68 | NFR-09 | Medium | **Pass** 14/12 | production, built-in browser | real clock; idle 12:42:33–13:03:10 |
| TC-69 | NFR-10 | High | **Pass** 14/12 (local and production) | `nfr.spec.ts` + [production-checks.sql](production-checks.sql) | base |

**F01 and F02 runs (14/12).** Each spec was run twice with the same result. The following checks fail as expected (temporary copies, deleted afterwards):
- TC-71 expecting a new session after a wrong password;
- TC-73 expecting “Giữ cho kèo” on the soft-locked slot, or treating “Court 1” as private data;
- TC-84 expecting another saved phone number.

TC-70–TC-72 and TC-84 have no Section 4.2 specification, so their steps follow AC-01, AC-03, AC-04a, AC-05 and AC-51. Loan, please confirm them, as for #176.

**Observation on the TC-73 specification (4.2.15), not a defect.** The test data asks for a recruitment hold on 14:00–15:00 that is still valid at 10:30 on the same day. BR-07 ends such a hold at start − C = 08:00, so the API cannot create it. The scenario inserts it directly, with a deadline of 13:00 (the schema only requires the deadline to be no later than the start). Proposed fix in PA5: move the hold to a slot from 17:00, or the clock to before 08:00.

**F06 and F09 runs (14/12).** `f06.spec.ts` and `f09.spec.ts` were run twice in a row with the same result (11 passed each time; the step logs match apart from generated ids). The following checks fail as expected (temporary copies, deleted afterwards):
- TC-54 expecting the approval at 13:00:00 to be granted;
- TC-57 expecting an Average player to join after the range was narrowed;
- TC-77 expecting the run 3 deadline at 13:00 on D + 3 instead of 10:00 on D + 2;
- TC-88 expecting the post to stay Full;
- TC-63 expecting Player B's conversion to succeed;
- TC-64 expecting the booking at the old price VND 300,000;
- TC-65 expecting the conversion to fail on the suspended court;
- TC-66 expecting a second booking.

TC-55–TC-57, TC-64–TC-66 and TC-88 have no Section 4.2 specification, so their steps follow AC-30, AC-32, AC-33, AC-47, AC-48, AC-45e, AC-46, AC-31 and AC-34 (DT-3 rules R2, R4, R5 and R8). Loan, please confirm them, as for #176.

**Observations, not defects.**
- TC-54 step 3: after the hold expired, the approval is not granted, but the API answers HTTP 200 with the request now Invalid instead of an error code (the expiry is applied on that read, AC-43). The specification names no HTTP code; M-04 shows no "Duyệt" button at 13:00, so a host cannot try it from the page.
- TC-64 run 1: the modal closes as soon as the page reloads the expired post, so the reason is not kept inside the modal; M-04 shows it instead ("Kèo không còn sân: hạn giữ sân đã qua mà chưa xác nhận đặt sân.").

**TC-68 and TC-69 (14/12).** Neither has a Section 4.2 specification; the steps follow the verification methods of NFR-09 and NFR-10 (SRS Table 3.3).
- TC-68: a first measurement after 21 minutes without requests (12:18–12:39) had no record counts from before, so it was repeated: Phúc took the counts at 13:03:00 while the API was idle (12:42:33–13:03:10), then G-01 was opened in the built-in browser of the Claude desktop app: the loading state and the waking banner were shown, no error page, and the first court-list request was served after about 18 s (limit 90 s). The build is the one `/health` reports.
- TC-69: `nfr.spec.ts` ran twice with the same result. The scan is checked by controls: the e-mail of the run is found in the responses and the dump, and the requests in the logs, while the marked passwords are not. Requiring a cost of at least 11 makes the run fail, as expected (temporary copy, deleted afterwards).
- Production part of TC-69, run by Phúc with [production-checks.sql](production-checks.sql) (read-only; counts, hash prefixes and costs only): 13 of 13 accounts are bcrypt `$2a$10$`, cost 10.
- TC-68 record counts, read-only SQL by Phúc: 13:03:00 (idle) and 13:08:24 (after the wake-up) both give accounts 13, courts 4, price rules 1, claims 9, bookings 5, posts 4, join requests 3, notifications 7.
