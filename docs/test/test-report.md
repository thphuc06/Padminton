# Test Report – Padminton

Team T05 · PA5 test runs · Status: **in progress** · Last updated: 08/12/2026

This report records the execution of the test cases in [test-cases.md](test-cases.md) against the test plan in [test-plan.md](test-plan.md). It is updated after each test session and is the source for T05-PA5 Sections 3.1–3.5.

## 1. Test execution summary

**Table 1 - Test execution summary by level**

| Level | Test cases | Planned | Executed | Passed | Failed | Blocked |
| --- | --- | --- | --- | --- | --- | --- |
| Unit and integration | TC-01–TC-13 | 13 | 0 | 0 | 0 | 0 |
| System (UI) | TC-20–TC-39 | 20 | 20 | 20 | 0 | 0 |
| System (error, rejected and non-functional cases) | TC-40–TC-69 | 30 | 0 | 0 | 0 | 0 |
| Acceptance | TC-70–TC-89 | 20 | 0 | 0 | 0 | 0 |
| **Total** |  | **83** | **20** | **20** | **0** | **0** |

Test cases TC-01–TC-13 are automated and run in CI on every pull request (Section 2); their results are recorded in Table 3 once Phúc confirms them case by case.

**Exit criteria (test plan, Table 2.6).** Not yet assessed: the system and acceptance runs are in progress until 19/12/2026. Open Critical or High defects: 1 (#225).

## 2. Automated tests

**Table 2 - Automated test runs**

| Suite | Tool | Result | Run |
| --- | --- | --- | --- |
| Backend unit and integration tests | pytest | 626 passed | [CI run 47824191641](https://github.com/thphuc06/Padminton/actions/runs/47824191641), 07/12/2026 |
| Coverage of the backend | pytest-cov | Line coverage 98.8% (gate: at least 70%, NFR-13): passed | [CI run 47824191641](https://github.com/thphuc06/Padminton/actions/runs/47824191641), 07/12/2026 |
| End-to-end tests (Chromium, Firefox, WebKit) | Playwright | 114 passed | [CI run 47972016096](https://github.com/thphuc06/Padminton/actions/runs/47972016096), 08/12/2026 |

The latest run on `main` (47972016096, 08/12/2026) failed in `backend-tests` because of defect #225; the end-to-end job of the same run passed.

## 3. Test case results

**Table 3 - Test case results**

| Test case | Run by | Actual result | Status | Defect ID | Environment |
| --- | --- | --- | --- | --- | --- |
| TC-01 | Phúc (CI) | Not run yet |  |  |  |
| TC-02 | Phúc (CI) | Not run yet |  |  |  |
| TC-03 | Phúc (CI) | Not run yet |  |  |  |
| TC-04 | Phúc (CI) | Not run yet |  |  |  |
| TC-05 | Phúc (CI) | Not run yet |  |  |  |
| TC-06 | Phúc (CI) | Not run yet |  |  |  |
| TC-07 | Phúc (CI) | Not run yet |  |  |  |
| TC-08 | Phúc (CI) | Not run yet |  |  |  |
| TC-09 | Phúc (CI) | Not run yet |  |  |  |
| TC-10 | Phúc (CI) | Not run yet |  |  |  |
| TC-11 | Phúc (CI) | Not run yet |  |  |  |
| TC-12 | Phúc (CI) | Not run yet |  |  |  |
| TC-13 | Phúc (CI) | Not run yet |  |  |  |
| TC-20 | Linh | 7-character password rejected with a password error; no account created | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-21 | Linh | 8-character password accepted; display names of 1 and 50 characters accepted | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-22 | Linh | Password with letters only rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-23 | Linh | Empty and 51-character display names rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-24 | Linh | Invalid format rejected while typing; duplicate e-mail rejected after submit with "Email này đã được dùng…"; no account created | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-25 | Linh | Missing skill level and empty phone number rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-26 | Linh | Saving an empty phone number in the profile is rejected; the old number is kept | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-27 | Linh | Empty title, 101-character title and 501-character description rejected; no post or hold saved | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-28 | Linh | Titles of 1 and 100 characters and a 500-character description accepted; h = 4, a = 5 gives N = 9 and 5 places left | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-29 | Linh | Image larger than 5 MB and GIF file rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-30 | Linh | Skill range [Good, Average] rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-31 | Linh | Group sizes 0, 3 and 1.5 rejected with r = 2 | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-32 | Linh | 200-character message accepted; the field stops input at 200 characters, so a 201-character message cannot be entered | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-33 | Linh | Posts sorted by the lowest accepted skill level, ties by start time, in both directions | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-34 | Linh | Filter by Average and date shows only matching posts (start-time range filter) | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-35 | Linh | Filter with no match shows the no-matching-sessions message | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-36 | Linh | Slot statuses use text or icons; skill levels are labeled self-reported | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-37 | Linh | h = 0 and a = 0 rejected | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-38 | Linh | No horizontal scroll on the Must-have screens at 360, 768, 1280 and 1920 px | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-39 | Linh | Direct booking completed with the keyboard only; focus always visible | Pass | – | Production, Chrome desktop, 08/12/2026 |
| TC-40 | Minh | Not run yet |  |  |  |
| TC-41 | Minh | Not run yet |  |  |  |
| TC-42 | Minh | Not run yet |  |  |  |
| TC-43 | Minh | Not run yet |  |  |  |
| TC-44 | Minh | Not run yet |  |  |  |
| TC-45 | Minh | Not run yet |  |  |  |
| TC-46 | Minh | Not run yet |  |  |  |
| TC-47 | Minh | Not run yet |  |  |  |
| TC-48 | Minh | Not run yet |  |  |  |
| TC-49 | Minh | Not run yet |  |  |  |
| TC-50 | Minh | Not run yet |  |  |  |
| TC-51 | Minh | Not run yet |  |  |  |
| TC-52 | Minh | Not run yet |  |  |  |
| TC-53 | Minh | Not run yet |  |  |  |
| TC-54 | Phúc | Not run yet |  |  |  |
| TC-55 | Phúc | Not run yet |  |  |  |
| TC-56 | Phúc | Not run yet |  |  |  |
| TC-57 | Phúc | Not run yet |  |  |  |
| TC-58 | Minh | Not run yet |  |  |  |
| TC-59 | Minh | Not run yet |  |  |  |
| TC-60 | Minh | Not run yet |  |  |  |
| TC-61 | Minh | Not run yet |  |  |  |
| TC-62 | Minh | Not run yet |  |  |  |
| TC-63 | Phúc | Not run yet |  |  |  |
| TC-64 | Phúc | Not run yet |  |  |  |
| TC-65 | Phúc | Not run yet |  |  |  |
| TC-66 | Phúc | Not run yet |  |  |  |
| TC-67 | Minh | Not run yet |  |  |  |
| TC-68 | Phúc | Not run yet |  |  |  |
| TC-69 | Phúc | Not run yet |  |  |  |
| TC-70 | Phúc | Not run yet |  |  |  |
| TC-71 | Phúc | Not run yet |  |  |  |
| TC-72 | Phúc | Not run yet |  |  |  |
| TC-73 | Phúc | Not run yet |  |  |  |
| TC-74 | Minh | Not run yet |  |  |  |
| TC-75 | Minh | Not run yet |  |  |  |
| TC-76 | Minh | Not run yet |  |  |  |
| TC-77 | Phúc | Not run yet |  |  |  |
| TC-78 | Minh | Not run yet |  |  |  |
| TC-79 | Minh | Not run yet |  |  |  |
| TC-80 | Minh | Not run yet |  |  |  |
| TC-81 | Minh | Not run yet |  |  |  |
| TC-82 | Minh | Not run yet |  |  |  |
| TC-83 | Minh | Not run yet |  |  |  |
| TC-84 | Phúc | Not run yet |  |  |  |
| TC-85 | Minh | Not run yet |  |  |  |
| TC-86 | Phúc | Not run yet |  |  |  |
| TC-87 | Minh | Not run yet |  |  |  |
| TC-88 | Phúc | Not run yet |  |  |  |
| TC-89 | Linh | Not run yet |  |  |  |

## 4. Defects

**Table 4 - Defect list**

| ID | Summary | Severity | Priority | Status | Found by | Fixed in |
| --- | --- | --- | --- | --- | --- | --- |
| [#208](https://github.com/thphuc06/Padminton/issues/208) | Defects found in the F01/F02 review: the request transaction is committed after the response, unsafe return addresses after log-in, a tab does not follow a log-in in another tab | Not set | Not set | Closed (04/12/2026) | Code review of #204–#207 | [PR #209](https://github.com/thphuc06/Padminton/pull/209) |
| [#225](https://github.com/thphuc06/Padminton/issues/225) | The AC-07 schedule test fails from 08/12/2026 because it depends on the real date; CI is red on `main` | High | P1 | Open | Test runs of #175 | – |

## 5. Usability and browser checks

| Check | Requirement | Status |
| --- | --- | --- |
| Moderated usability test TC-89 (5 first-time users) | NFR-04 | Planned for 14–17/12/2026 |
| Manual smoke test on Chrome, Edge, Firefox, Safari and Safari on iOS | NFR-12 | Planned for 15–16/12/2026 |
