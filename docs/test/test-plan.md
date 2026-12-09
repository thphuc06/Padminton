# Test Plan – Padminton

Team T05 · Source: T05-PA4, Section 2 (Test Plan).

## 2. Test Plan

### 2.1 Objectives and Scope

Testing in PA5 shall show that Padminton meets the PA2 requirements baseline, as changed in PA3 Section 8, before the PA5 gate in PA1 Section 4.1. The objectives are:

- Verify that every Must-have feature (F01-F09) meets its functional requirements and passes its acceptance criteria in PA2 Section 5.4.
- Verify the three critical design goals of PA3: no court interval is allocated twice (DG-01, BR-04, NFR-08), time rules use only the server clock (DG-02, NFR-07), and roles, ownership and personal data are checked on the server (DG-03, NFR-11, NFR-15).
- Measure the non-functional requirements NFR-01 to NFR-16 with the verification methods stated in PA2 Section 5.2 (Section 2.3).
- Find defects before they reach main: unit and integration tests run in GitHub Actions on every pull request.
- Produce the evidence for the PA5 gate: executed test cases with results, recorded defects, a coverage report and the test report (WBS 5.5.1).

Table 2.1a lists the features to be tested and Table 2.1b the items that are not tested. Test types that are not performed, such as stress testing, are listed in Section 2.3.

**Table 2.1a - Features to be tested**

| Feature | Requirements | Use cases | Acceptance criteria | Test levels |
| --- | --- | --- | --- | --- |
| F01 Accounts and Authorization | FR-01-FR-06 | UC-01, UC-02, UC-03, UC-13 | AC-01-AC-06, AC-51, AC-52 | Unit, integration, system, acceptance |
| F02 Court Information and Availability | FR-07-FR-09 | UC-04 | AC-07, AC-08 | Unit, integration, system, acceptance |
| F03 Direct Court Booking | FR-10-FR-17 | UC-05, UC-14 | AC-09-AC-14 | Unit, integration, system, acceptance |
| F04 Booking Cancellation | FR-18-FR-21 | UC-06 | AC-15-AC-17 | Unit, integration, system, acceptance |
| F05 Court and Price Management | FR-22-FR-29, FR-53 | UC-07, UC-12, UC-14, UC-17 | AC-18-AC-25 (including AC-21a-AC-21e and AC-25a-AC-25e) | Unit, integration, system, acceptance |
| F06 Recruitment Posts with Court Holds | FR-30-FR-35 | UC-08, UC-14, UC-18 | AC-26-AC-34 | Unit, integration, system, acceptance |
| F07 Recruitment Board Filtering and Sorting | FR-36-FR-38 | UC-09 | AC-35, AC-36 | Unit, integration, system, acceptance |
| F08 Join Requests and Host Review | FR-39-FR-46 | UC-10, UC-11 | AC-37-AC-44 | Unit, integration, system, acceptance |
| F09 Confirm Court Booking from a Recruitment Post | FR-47-FR-49 | UC-14, UC-15 | AC-45-AC-48 | Unit, integration, system, acceptance |
| Non-functional requirements | NFR-01-NFR-16 | - | - | As mapped in Table 2.3 |

**Table 2.1b - Items not to be tested**

| Item | Reason |
| --- | --- |
| F10 In-App Notifications (FR-50-FR-52, UC-16) | Could-have; built only after F01-F09 are complete (PA2 Section 2.1). If it is built in PA5, test cases for AC-49 and AC-50 are added and run in the regression cycle; otherwise the PA5 test report lists it as not tested. |
| Out-of-scope functions in PA2 Section 2.1: online payment, chat, automatic matchmaking, skill verification, other venues, e-mail and push notifications, ratings, analytics, native mobile apps, password reset, withdrawing a post or a join request | Not part of the product, so there is nothing to test. |
| Internal behavior of Supabase Auth, Supabase Storage, Vercel and Render | Managed third-party services. Tests cover only how Padminton uses them: registration through the API, JWT verification and the role read from the profile (ADR-002), the bcrypt hash check of NFR-10 (TC-69), the upload rules of NFR-03 and the cold start of NFR-09 (TC-68). Log-in latency is not part of NFR-02 (PA3 Section 8, change 7). |

### 2.2 Test Levels

The test levels follow the V-model in PA1. Unit tests check the class design (PA3 Section 4), integration tests check the architecture and data design (PA3 Sections 3 and 5), system tests check the SRS, and acceptance tests check the PA2 acceptance criteria. No member runs system or acceptance tests on a feature they implemented (cross-testing rule, PA1 WBS 5.3.3 and 5.3.7). The environments named in Table 2.2 are described in Section 2.5.

**Table 2.2 - Test levels**

| Level | Target | Responsible | Approach / tools | Test cases |
| --- | --- | --- | --- | --- |
| Unit | Business-rule classes of the service layer (PA3 Section 4.2): PricePolicy, IntervalPolicy, AccessPolicy, BookingService, RecruitmentService and the soft lock, hold, join request, cancellation and external booking rules | Each developer for their own features: Minh (F01, F02, F06, F09), Loan (F03, F04, F05, F08, F10), Phúc (F07). Phúc sets the test conventions and the CI coverage gate. | pytest and pytest-cov on the developers' machines and in CI. Clock is replaced with a frozen clock through FastAPI dependency overrides (PA3 Section 4.6), and repositories with in-memory fakes, so no HTTP or database is needed. | TC-01-TC-13 (unit part) |
| Integration | API + database: FastAPI endpoints with PostgreSQL, the exclusion constraint ex_court_claims_no_overlap, transactions and row locks, JWT verification and Supabase Storage uploads | Phúc (main); developers add API tests for their own endpoints | pytest with the FastAPI TestClient against the local Supabase stack in CI, built from the migrations and seeded; each test runs in a transaction that is rolled back. Concurrency tests send parallel requests (NFR-08). Runs on every pull request. | TC-01-TC-13 (integration part); tests for NFR-03, NFR-07, NFR-08 and NFR-11 |
| System | The complete system against the SRS: error and rejected cases, UI behavior and non-functional requirements | Written by Linh (UI) and Minh (error and rejected cases). Run by Linh for the UI cases, by Minh for F03-F05, F07, F08 (and F10 if built) and TC-67, and by Phúc for F01, F02, F06, F09, including TC-68 and TC-69. | Manual and Playwright runs in the system test environment, with the test clock for exact times; Playwright on Chromium, Firefox and WebKit at 360-1920 px (NFR-12); Lighthouse (NFR-05); Locust (NFR-01, NFR-02); production only for the checks listed in Section 2.5 | TC-20-TC-39 (UI), TC-40-TC-69 (error, rejected and non-functional cases) |
| Acceptance | Acceptance criteria of the Must-have features F01-F09 (PA2 Section 5.4) | Written by Loan (BA). Run by Minh for F03-F05, F07, F08 and by Phúc for F01, F02, F06, F09. Loan confirms the expected results. Linh runs the NFR-04 usability test, because it measures direct booking (F03), which Loan implements. | Given/When/Then scenarios run in the system test environment; at least 2 use cases × 2 scenarios automated with Playwright (WBS 5.2.2); moderated usability test on production (NFR-04) | TC-70-TC-89 |

### 2.3 Test Types

Functional, non-functional and regression testing all apply. Functional tests cover every Must-have functional requirement (FR-01-FR-49, FR-53) through its acceptance criteria. Non-functional tests verify each of NFR-01-NFR-16 with the verification method fixed in PA2 Section 5.2. Regression testing re-runs the automated suite on every change. Table 2.3 shows how each type is applied, at which level and in which test cases. The Could-have requirements FR-50-FR-52 (F10) are tested only if the feature is delivered.

**Table 2.3 - Test types and how they are applied**

| Type | Requirements | How it is applied | Level / environment | Test cases |
| --- | --- | --- | --- | --- |
| Functional | FR-01-FR-49, FR-53; BR-01-BR-22; AC-01-AC-48, AC-51, AC-52 | Requirements- and use-case-based tests derived from the PA2 acceptance criteria, with EP and BVA for input fields (Section 3.1) and decision tables for combined rules (Section 3.2). Successful flows are covered by acceptance tests, and rejected or failing cases by system tests. Time-based rules are checked at exact boundaries with the test clock (Section 2.5). | Unit, integration, system and acceptance; CI and system test environment | TC-01-TC-89 |
| Performance | NFR-01, NFR-02 | Locust load tests with a 1-minute ramp-up and a 5-minute steady state: 10 users on the schedule and board endpoints in production (P95 ≤ 1.0 s), and 5 users for each state-changing request type on the test project (P95 ≤ 2.0 s). | System; production and system test environment | TC-67 |
| Reliability and robustness | NFR-06, NFR-07, NFR-08, NFR-09 | Server-error ratio (at most 5 HTTP 5xx per 1,000 requests) from the request log and load reports; time-based rules at expiry − 1 s, expiry and expiry + 1 s, and cancellations at start − C and start − C + 1 s, with a frozen or test clock; 50 parallel claim requests, concurrent approvals and concurrent cancellations; first request after the API sleeps served within 90 s with a loading state. | Integration (CI) and system | TC-01-TC-03, TC-07, TC-08 (NFR-07, NFR-08), TC-46, TC-47, TC-54, TC-61, TC-64, TC-67, TC-68 |
| Security and privacy | NFR-10, NFR-11, NFR-15; BR-01, BR-16 | Access-control matrix that calls every protected endpoint as guest, player, non-owner host, owner host and administrator and expects HTTP 401 or 403 with 100% conformance; direct API calls that bypass the UI; checks that public responses and responses to other players contain no contact data, except the phone numbers that a host and an approved requester see until the start time (BR-16); inspection of auth.users for bcrypt hashes with a cost of at least 10 [5], and a search of logs and responses for the test passwords. | Integration (CI) and system | TC-09, TC-10 (NFR-11), TC-48, TC-52, TC-53, TC-62, TC-69 |
| Usability, accessibility and ethics | NFR-04, NFR-05, NFR-16 | Moderated usability test with 5 first-time users who book a court from G-02 to P-03 (at least 4 of 5 within 3 minutes and with at most one error); Lighthouse audit and keyboard-only run on each key screen; checklist that every screen showing a skill level labels it “self-reported” and that players are not ranked or rated. | System and acceptance; production | TC-36, TC-39; TC-89 (NFR-04) |
| Portability | NFR-12 | Playwright end-to-end tests of the Must-have flows on Chromium, Firefox and WebKit at 360, 768, 1280 and 1920 px, plus a manual smoke test on the two latest stable versions of Chrome, Edge and Firefox and on Safari on iOS; Safari on macOS is covered by the Playwright WebKit tests (Table 2.5b). | System; CI, system test environment and production | TC-38; manual smoke test |
| Capacity and cost | NFR-03, NFR-14 | Image uploads of 5,242,879, 5,242,880 and 5,242,881 bytes, unsupported formats and a fourth image, checking that no rejected file reaches storage; weekly check of the Supabase, Render and Vercel usage dashboards (at most 250 MB database, 500 MB files, 0 VND), recorded in the weekly status report. | Integration and system; production dashboards | TC-11, TC-12 (NFR-03), TC-29; weekly status report (NFR-14) |
| Regression | All Must-have FRs; NFR-13 | Every pull request runs all automated test cases (unit, integration and Playwright) in CI. A merge into main needs a passing run and one approval from another member, and the coverage report must show at least 70% line coverage of the business-rule modules. After a defect fix, the failing test case and the other test cases of the same feature are re-run. Before the final PA5 deployment, all automated test cases run in the system test environment and a smoke check runs on production. | Unit, integration and system; CI and system test environment | All test cases marked Automated = Yes in Section 4.1 |

Types not performed. Stress and endurance tests beyond the NFR-01 and NFR-02 loads are not run, because no requirement sets a higher load and the free hosting plans would throttle them (PA1 risk R4). Penetration testing with external tools is outside the course scope; access control and privacy are covered by the security tests above. Installation testing does not apply, because Padminton is a web application that needs no installation (PA2 Section 2.1).

### 2.4 Test Design Techniques

Test cases are derived from the PA2 functional requirements, business rules and acceptance criteria. Table 2.4 maps each feature to the techniques used, with the abbreviations of the Technique column in Section 4.1: EP, BVA, DT (decision table), State (state transition) and UC-based. Section 3.1 lists the equivalence partitions and boundary values, and Section 3.2 the decision tables DT-1 (direct booking confirmation), DT-2 (booking cancellation) and DT-3 (hold conversion).

**Table 2.4 - Test design techniques by feature**

| Feature / requirement | Technique | Applied to | Recorded in |
| --- | --- | --- | --- |
| F01 (FR-01-FR-06) | EP, BVA, UC-based | Password 7 / 8 characters, display name 0 / 1 / 50 / 51, email format, empty phone, skill level (AC-01, AC-02, AC-52); log-in and log-out flows (UC-02, UC-03) | Section 3.1; UC-01-UC-03, UC-13 |
| Authorization (FR-05, NFR-11) | DT (role × ownership × endpoint) | Guest, player, non-owner host, owner host and administrator on every protected endpoint, with the expected 401, 403 or success response | Table 2.3 (security); TC-09, TC-10 |
| F02 (FR-07-FR-09) | DT, BVA | One slot label from the claim state: Booked, Held with claim type, Unavailable, Available (AC-07); hold expiry at 12:59:59 / 13:00:00 (AC-08) | Section 3.1; UC-04 |
| F03 (FR-10-FR-17) | DT, BVA, State | DT-1 rules R1-R8 (AC-09, AC-11, AC-12); headcount p = 0 / 1 and 1.5 (BR-18); server time 17:59:59 / 18:00:00 for an 18:00 start (BR-03); soft lock read at 10:14:59 / 10:15:00 (AC-13); soft lock Valid → Converted, Expired or Released (AC-14); concurrent claims on one interval (AC-10, AC-24, NFR-08) | Section 3.1; Section 3.2 (DT-1) |
| F04 (FR-18-FR-21) | DT, BVA, State | DT-2 rules R1-R9 (role × booking source × ownership × status × time; AC-15, AC-16); deadline 12:00:00 / 12:00:01 (BR-06); Confirmed → Canceled and a repeated request (FR-20); linked post becomes Court Canceled (AC-17) | Section 3.1; Section 3.2 (DT-2) |
| F05 (FR-22-FR-29, FR-53) | EP, State, UC-based | Court Active / Suspended (AC-19); operating-hour change with and without affected bookings (AC-20); 17 slots with peak prices (AC-18); external booking entry and the facility schedule (AC-21-AC-25) | UC-07, UC-12, UC-14, UC-17 |
| F06 (FR-30-FR-35) | EP, BVA, State | Title 0 / 1 / 100 / 101, description 500 / 501, images 3 / 4 and 5,242,880 / 5,242,881 bytes, skill range order, h and a; hold creation at 12:30:00 / 12:30:01 (BR-07); a third hold when L = 2 (AC-30); edit with a = q − 1 / q (BR-22); hold Valid → Expired and post Recruiting → Closed (AC-29) | Section 3.1; UC-08, UC-18 |
| F07 (FR-36-FR-38) | EP, UC-based | Filters on skill, date and start time combined with AND; sort by start time or skill in both directions, with a tie on the lowest level; empty result (AC-35, AC-36) | Section 3.1; UC-09 |
| F08 (FR-39-FR-46) | EP, BVA, State, UC-based | Group size k = 0 / 1 / 2 / 3 with r = 2 and message 200 / 201 (AC-38); submission conditions (BR-11, BR-13); request Pending → Approved, Rejected or Invalid; concurrent approvals keep q ≤ a (AC-40, NFR-08) | Section 3.1; UC-10, UC-11 |
| F09 (FR-47-FR-49) | DT, BVA, State | DT-3 rules R1-R8 (AC-45-AC-48); p = h + q − 1 / h + q; confirmation at the hold expiry 13:00:00; hold Valid → Converted to Booking | Section 3.1; Section 3.2 (DT-3) |
| NFR-01-NFR-16 | Requirements-based | The verification method of each NFR in PA2 Section 5.2 | Table 2.3 |
| Unit tests of the business-rule modules | Statement and decision coverage | Line coverage measured with pytest-cov; branch coverage (--cov-branch) is also reported to show decisions not yet tested | Section 2.6 (coverage gate) |

State transition tests use the lifecycle in PA2 Table 5.3b and the state machine diagrams in PA3 Section 4.5. Each valid transition is tested once, and each entity also gets at least one invalid transition, for example confirming with an expired soft lock or reopening a Closed post. Exact time boundaries are tested with a frozen clock at the unit and integration levels and with the test clock of the system test environment (Section 2.5); production always uses the real server clock.

### 2.5 Test Environment and Test Data

Testing uses four environments, all running the same Docker image of the API (DG-07). Unit and integration tests run on the developers' machines and in CI against a local Supabase stack. System and acceptance tests run in a dedicated test environment whose server time can be set. Production is used only for checks that need the real hosting (NFR-01, NFR-04, NFR-05, NFR-09, NFR-12).

**Table 2.5a - Test environments**

| Environment | Hardware / platform | Software and configuration | Used for |
| --- | --- | --- | --- |
| Local development | Members' laptops: Windows 10/11, macOS or Linux, 8 GB RAM or more | Docker Desktop, Python 3.12, Node.js (LTS) and the Supabase CLI [6], which runs a local Supabase stack (PostgreSQL with btree_gist, Supabase Auth, Storage). The schema is loaded from the migrations in supabase/migrations; Docker Compose starts the API against the stack. | Unit and integration tests while coding; reproducing defects |
| Continuous integration | GitHub Actions hosted Ubuntu runners | The same API image and local Supabase stack, started by the Supabase CLI. pytest with a coverage report; Playwright with Chromium, Firefox and WebKit against the seeded stack. | Every pull request: unit and integration tests, coverage (NFR-13), concurrency (NFR-08), access-control matrix (NFR-11), automated end-to-end tests (NFR-12) and regression |
| System test environment | A second free Render web service for the test API (512 MB RAM, 0.1 CPU) [3], a separate Supabase test project on the free plan and a Vercel preview build of the SPA that calls the test API | The API runs with APP_ENV=test, which enables the test clock. The test project holds the base configuration, test accounts and scenario data and is reset before each test session. The test API shares the workspace's 750 free Render instance hours per month [2] and uses them only while awake, so the hosting cost stays 0 VND (NFR-14). | UI, system and acceptance test cases (TC-20-TC-89), including all exact-time cases; NFR-02 load tests; NFR-10 password check (TC-69) |
| Production | Vercel (SPA); Render free web service for the API (512 MB RAM, 0.1 CPU) [3]; production Supabase project on the free plan (500 MB database, 1 GB file storage) [4] | Planned set-up (first deployment in progress, WBS 4.3): real configuration; the test clock is disabled and the real server clock is always used. Data is changed only through the test accounts and removed after each session. | NFR-01 load test (TC-67), cold start (NFR-09, TC-68), manual browser smoke test (NFR-12), Lighthouse audit (NFR-05), usability test (NFR-04) and the final smoke check |

**Database and file storage.** Every environment builds the database from the same migrations, whose first migration is the PA3 Section 5 schema: the exclusion constraint ex_court_claims_no_overlap (btree_gist), the CHECK and UNIQUE constraints, Row Level Security on every public table and the post-images bucket (JPG or PNG, at most 5,242,880 bytes). Public sign-up is disabled in Supabase Auth; administrator accounts and the single venues row are created by a seed script (PA3 Section 5.1).

**Server time.** Time-based rules read the time only from the Clock component, and the API writes business timestamps from the same clock (ADR-004). Unit and integration tests replace Clock with a frozen clock through FastAPI dependency overrides. In the system test environment, APP_ENV=test enables a test clock that the tester sets to the time stated in a test case through a test-only endpoint; production builds do not register this endpoint. Test date D is a future date set by the seed script (seven days after the test session), so every time that a tester sets is later than the database clock. Test cases that need exact times, such as TC-47, TC-54 and TC-64, therefore run only in CI or in the system test environment.

**Load-test client.** Load tests use Locust [7], an open-source Python tool, so the scripts are written in the same language as the pytest suite. Locust runs on one team laptop with a stable connection, and each report records the client location, the number of virtual users and the P95 latency per endpoint (TC-67).

**Table 2.5b - Browsers and devices**

| Check | Browsers / devices | Viewports | Requirement |
| --- | --- | --- | --- |
| Automated end-to-end tests | Playwright [8] with Chromium, Firefox and WebKit, in CI and in the system test environment | 360, 768, 1280 and 1920 px | NFR-12 |
| Manual smoke test | The two latest stable versions of Chrome, Edge and Firefox on Windows 10/11, and Safari on iOS (a team member's iPhone). The team has no Mac, so Safari on macOS is covered by the Playwright WebKit tests in CI. Each result records the browser name and exact version, the operating system and the viewport width. | 360 px (phone), 1280 and 1920 px (desktop) | NFR-12 |
| Accessibility | Lighthouse accessibility audit in Chrome DevTools [9] on each key screen, plus a keyboard-only run of each screen's main task | 1280 px | NFR-05 |
| Usability | Chrome on a laptop; 5 participants from outside the team using pre-created test accounts | 1280 px or wider | NFR-04 |

**Table 2.5c - Test accounts**

| Account | Role | Profile data | Used for |
| --- | --- | --- | --- |
| `playera@padminton.vn` | Player (Player A) | Nguyen Van An; 0901000001; Average | Host of posts and owner of holds and web bookings (TC-40, TC-48, TC-54, TC-61, TC-63) |
| `playerb@padminton.vn` | Player (Player B) | Le Minh Khoa; 0901111222; Average | Second player and requester; name and phone match external booking E1 (TC-40, TC-48, TC-54, TC-61, TC-63) |
| `playerc@padminton.vn` | Player (Player C) | Tran Thi Cuc; 0901000003; Average | Requester (TC-54, TC-61) |
| `playerd@padminton.vn` | Player (Player D) | Pham Van Duc; 0901000004; Average | Requester (TC-54, TC-61) |
| `playere@padminton.vn` | Player (Player E) | Hoang Thi Em; 0901000005; Above Average | Requester with a higher skill level (AC-37) |
| `playerf@padminton.vn` | Player (Player F) | Dang Van Phong; 0901000006; Below Average | Requester outside an [Average, Good] range (AC-38b, TC-58) |
| `admin1@padminton.vn` | Administrator | Created by the seed script | Court configuration, schedule and external bookings (TC-48) |
| `admin2@padminton.vn` | Administrator | Created by the seed script | Cancels an external booking entered by another administrator (AC-15b) |
| `testNN@padminton.vn` | None (not registered) | - | Registration test cases; NN is the test case number (e.g. `test20@padminton.vn`) |

Profile data lists display name, contact phone number and self-reported skill level. All names and numbers are fictional. Passwords meet FR-01, are stored as GitHub Actions secrets and are shared only in the team's private channel; they are not written in test documents.

**Table 2.5d - Test data sets**

| Data set | Content | Used for |
| --- | --- | --- |
| Base configuration | One venues row; operating hours 05:00-22:00 (17 slots of 60 minutes); base price VND 120,000 and peak price VND 150,000 for 17:00-21:00; Courts 1-4, all Active | All functional test cases; matches AC-09 and AC-18 (the AC-18 test adds Court 5) |
| Scenario data | Bookings, holds, soft locks, posts and join requests created for each test case on date D or D + 1 by pytest fixtures or seed SQL, exactly as stated in the test case's pre-conditions | Unit, integration, system and acceptance test cases |
| Load data set (NFR-01) | Generated by script, as in the PA3 index check (Section 5.3.2): 6 courts over 14 days, 200 accounts, 504 bookings, 112 posts with holds, 336 join requests and 200 notifications, plus one free interval or post for each virtual user. Seeded on production and on the Supabase test project before TC-67 and removed afterwards. | TC-67 (NFR-01, NFR-02, NFR-06) |
| Image files | sample.jpg and sample.png (each at most 300 KB); boundary files of 5,242,879, 5,242,880 and 5,242,881 bytes; sample.gif, sample.webp and sample.pdf | Post images (BR-17, NFR-03) |

**Data reset and privacy.** Integration tests run each test inside a transaction that is rolled back. Before each system test session, a reset script empties the application tables of the test project and the test objects in the post-images bucket, then reloads the base configuration and scenario data while keeping the test accounts; TC-61 and TC-67 also reset the data between repetitions. All test data is fictional and no real personal data is used (NFR-15).

### 2.6 Entry and Exit Criteria

A level starts when its entry criteria are met and ends when its exit criteria are met. The exit criteria of the system and acceptance levels make up the testing part of the PA5 gate in PA1 Section 4.1. They allow no open Critical or High defect, which is stricter than the PA1 gate (no open Critical defect); this is recorded as a change to the PA1 baseline.

**Table 2.6 - Entry and exit criteria by test level**

| Level | Entry criteria | Exit criteria |
| --- | --- | --- |
| Unit | The module's code is on a feature branch, lint passes, and the test conventions from WBS 4.3.1 are in the repository. | All unit tests pass in CI on every pull request. Line coverage of the business-rule modules (pricing, booking, soft lock, hold, join request, cancellation, external booking) is at least 70% (NFR-13). A pull request with a failing test is not merged. |
| Integration | Unit tests pass; the migrations apply to the local Supabase stack; the base configuration and the test accounts (Table 2.5c) are loaded. | All integration test cases pass on main. The NFR-07 and NFR-08 tests show 0 violations, and the NFR-11 access-control matrix is 100% conformant. |
| System | Integration exit criteria are met for the features under test; the build is deployed to the system test environment (Section 2.5); the test data have been reset and the scenario data loaded; the smoke test passes (log-in, court schedule, one booking). | 100% of the Must-have system and UI test cases are executed and at least 90% pass. No Critical or High defect is open, and every failed test case has a GitHub issue. NFR results are recorded for the test report. |
| Acceptance | System exit criteria are met; F01-F09 are frozen, so only defect fixes are merged. | Every acceptance test case for F01-F09 passes. At least 2 use cases × 2 scenarios are automated and pass. No Critical or High defect is open. Results and any remaining Medium or Low defects are listed in the PA5 test report. |

**Suspension and resumption.** Testing in the system test environment or on production is suspended when the smoke test fails, when a Critical defect blocks the main flow of a feature, or when an environment is unavailable (an outage, a paused Supabase project or a reached quota; TR6, TR7). Testing resumes after the fix is deployed and the smoke test passes again. The test cases affected by the fix are run first.

### 2.7 Defect Management

Every defect is recorded as an issue in the GitHub repository thphuc06/Padminton with the label bug, one severity label (Table 2.7a) and one priority label (Table 2.7b), and it is tracked on the Padminton Tasks board like any other task.

**Table 2.7a - Defect severity**

| Severity | Definition |
| --- | --- |
| Critical | System crash, data loss, security breach; no workaround. In Padminton this includes a double allocation of a court interval, a time rule decided by the browser clock, and private data shown to an unauthorized user (DG-01 to DG-03). |
| High | Main function fails; workaround difficult |
| Medium | Function works incorrectly; workaround exists |
| Low | Cosmetic or minor issue |

Priority is set separately from severity and states how soon the defect must be fixed.

**Table 2.7b - Defect priority**

| Priority | Meaning | Target fix time |
| --- | --- | --- |
| P1 | Blocks testing or the demo | Fixed within 24 hours and retested the same day |
| P2 | Must be fixed before the PA5 gate | Fixed within 48 hours |
| P3 | Can wait | Fixed if time remains; otherwise listed as a known issue in the PA5 test report |

**Defect report.** Each defect issue contains:

- A title in the form action + function + failure, for example “Booking confirmation accepts an expired soft lock”.
- The related test case and requirement (TC, FR, NFR or AC IDs).
- The environment (Table 2.5a), the commit SHA of the build, and the browser, version and viewport width.
- Steps to reproduce with the test data and the server time set, the expected result and the actual result.
- Evidence: a screenshot, an API response, a log extract or a Playwright trace.
- Severity and priority.

**Defect workflow.** Each defect goes through these steps:

1. The tester opens the issue in To do and assigns the developer who owns the feature (PA1 Section 4.5).
2. The developer moves the issue to In progress, fixes it on a branch `fix/<issue number>`, adds a test that reproduces the defect, and opens a pull request with “Closes #N”.
3. After one approval and a passing CI run, the pull request is merged and the issue closes.
4. The tester who reported the defect retests it in the environment where it was found. If the retest fails, the tester reopens the issue.
5. After each group of fixes, Minh runs regression: the failing test case, the other test cases of the same feature and the full automated suite (Table 2.3, WBS 5.3.4).
6. Issues that are not defects, or are duplicates, are closed as not planned with a reason. Questions about what a requirement means go to Loan (BA) and follow the change process in PA1 Section 4.1.

Open defects by severity are reported in the weekly status reports W09 and W10 (metric “Open defects”).

### 2.8 Schedule, Responsibilities and Tools

**Schedule.** Table 2.8a follows the PA1 Gantt chart (WBS branches 4 and 5). The PA4 dates follow the decisions of the W08 Meeting 1. The PA5 dates are the PA1 baseline and are checked again at the PA5 planning meeting, where the extra effort from the PA2 changes (issue I-05) is estimated. If that estimate does not fit before 03/12, F10 is dropped first (PA1 Section 4.6) before the test window is shortened. Work on 5.1 and 5.2 starts on 26/11, as in the PA1 baseline, and runs in parallel with the PA4 review and submission, which the W08 Meeting 1 moved to 28/11. The runs from 04/12 to 06/12 share one system test environment, so each tester books a time slot on the task board before a session (TR4).

Actual dates: the project skeleton, CI, schema and test environment (WBS 4.3) were merged on 01/12, and the production deployment set-up started on 04/12. PA4 was submitted on 09/12. At the W09 Meeting 1 the PA5 code phase was moved to 10/12, with test runs on each merged feature and on 11-12/12 (W09 status report).

**Table 2.8a - Test schedule**

| Activity | WBS | Owner | Start | Finish | Output |
| --- | --- | --- | --- | --- | --- |
| Test plan (Section 2) | 4.1 | Phúc, Minh | 20/11 | 25/11 | Section 2 (#136) |
| Test design and test cases (Sections 3-4) | 4.2 | All members | 21/11 | 25/11 | EP/BVA, decision tables, TC-01-TC-89 (#137-#143) |
| Review of Sections 2-4 | 4.2 | Assigned reviewers | 26/11 | 26/11 | Review comments resolved |
| Traceability to test cases | 4.2.5 | Linh | 26/11 | 27/11 | Section 5 (#144) |
| Project skeleton, CI, schema and seed data, first deployment | 4.3 | Phúc | 19/11 | 24/11 | Technical items of the PA4 gate (in progress: the production deployment set-up started on 04/12) |
| PA4 export and submission | 4.4 | Linh | 28/11 | 28/11 | T05-PA4.pdf (#146) |
| Unit tests written with each feature | 5.1 | Developers | 26/11 | 03/12 | Unit tests in each feature pull request |
| System test environment and test data | 5.2.1 | Phúc | 26/11 | 30/11 | Test API with the test clock, Supabase test project, preview build, test accounts, seed and reset scripts (Section 2.5) |
| Automated integration tests | 5.2.3 | Phúc | 26/11 | 30/11 | pytest suite running in CI |
| E2E automation (at least 2 use cases × 2 scenarios) | 5.2.2 | Linh | 26/11 | 30/11 | Playwright scripts |
| Integration test run | 5.3.1 | Phúc | 04/12 | 06/12 | Integration test results |
| UI test run on desktop and mobile, with the manual browser smoke test (NFR-12) | 5.3.2 | Linh | 04/12 | 06/12 | UI test results, defect issues |
| System test run, F03-F05, F07, F08, F10 | 5.3.6 | Minh | 04/12 | 06/12 | System test results |
| Acceptance test run, F03-F05, F07, F08, F10 | 5.3.3 | Minh | 04/12 | 06/12 | Acceptance test results |
| System and acceptance test run, F01, F02, F06, F09, including the cold-start and password tests (TC-68, TC-69) | 5.3.7 | Phúc | 04/12 | 06/12 | System and acceptance test results; NFR-09 and NFR-10 results |
| Load test (TC-67) | 5.3 | Minh | 04/12 | 06/12 | Locust reports; NFR-01, NFR-02 and NFR-06 results |
| Moderated usability test (NFR-04) | 5.3 | Linh | 04/12 | 06/12 | Usability test sheets |
| Defect fixes, retest and regression | 5.3.4 | Minh (coordination); developers fix | 04/12 | 06/12 | Closed defects, regression results |
| Static analysis and CI quality reports | 5.3.5 | Minh | 04/12 | 06/12 | Lint, test and coverage reports |
| Final deployment and smoke check | 5.4.1 | Phúc | 07/12 | 08/12 | Smoke check on the production URL |
| Test report and exit-criteria assessment | 5.5.1 | Phúc | 07/12 | 08/12 | PA5 test report |

**Responsibilities.** Table 2.8b lists the test responsibilities of each member.

**Table 2.8b - Test responsibilities**

| Member | Test responsibilities |
| --- | --- |
| Trần Hoàng Phúc | Test plan (with Minh): Sections 2.1, 2.2, 2.4 and 2.6-2.9; unit and integration test cases TC-01-TC-13; CI test pipeline and coverage gate; system test environment and test data; integration test runs; system and acceptance runs for F01, F02, F06 and F09, which for F06 and F09 means running the system test cases that Minh wrote in TC-40-TC-69; cold-start and password tests (TC-68, TC-69); final smoke check; PA5 test report. Unit tests for F07. |
| Nguyễn Hữu Gia Minh | Test plan (with Phúc): Sections 2.3 and 2.5, the test tools and the technical risks; decision tables (Section 3.2); system test cases TC-40-TC-69; system and acceptance runs for F03-F05, F07, F08 and F10; load test (TC-67); defect coordination, retest and regression; static analysis reports. Unit tests for F01, F02, F06, F09. Backup for Linh's runs of F03-F05, F07 and F08. |
| Nguyễn Khánh Linh | Equivalence partitions and boundary values (Section 3.1); UI test cases TC-20-TC-39; Playwright E2E scripts; UI test runs on desktop and mobile, the manual browser smoke test (NFR-12) and the moderated usability test (NFR-04); traceability matrix (Section 5); open-defect metrics in the weekly status reports. |
| Bùi Thị Bích Loan | Acceptance test cases TC-70-TC-89 from the PA2 acceptance criteria; confirms expected results and answers requirement questions during test runs. Unit tests for F03, F04, F05, F08 and F10. Backup for Phúc's runs and for Linh's runs of F01, F02, F06 and F09. |

**Tools.** Table 2.8c lists the tools used at each test level and for each test type. All of them are free or open source, so the tool cost stays 0 VND (PA1 Section 4.6, NFR-14).

**Table 2.8c - Test tools**

| Tool | Purpose | Test level / type | Requirement / test cases |
| --- | --- | --- | --- |
| pytest | Unit tests of the business rules with a frozen Clock injected through FastAPI dependency overrides; integration tests of the API and database against the local Supabase stack; concurrency tests with parallel requests; image upload tests with the boundary files | Unit, integration | NFR-03, NFR-07, NFR-08; TC-01-TC-13 |
| FastAPI TestClient (httpx) | Sends requests directly to the API, including requests that bypass the UI and the access-control matrix as guest, player, non-owner host, owner host and administrator | Integration, system (API level) | NFR-11, NFR-15; TC-48, TC-52, TC-53, TC-62 |
| pytest-cov | Line-coverage report of the business-rule modules on every pull request | Unit (coverage) | NFR-13 (at least 70%) |
| Playwright | End-to-end browser tests on Chromium, Firefox and WebKit at 360-1920 px, including the automated use-case scenarios required for PA5 | System, acceptance, regression | NFR-12; the test cases marked Automated = Yes in Section 4.1 that run through the UI, including TC-38 |
| Locust | Load tests with a ramp-up and a steady state; reports the P95 latency and the error count per endpoint | System (performance) | NFR-01, NFR-02, NFR-06; TC-67 |
| Supabase CLI and Docker | Runs the local Supabase stack (PostgreSQL, Auth, Storage) and the API image for local and CI runs; applies the migrations, loads the seed data and resets the database | All automated levels | Section 2.5 |
| GitHub Actions | Runs linting, unit, integration and Playwright tests and the coverage report on every pull request; a merge into main needs a passing run and one approval from another member | Regression | NFR-13 |
| Lighthouse (Chrome DevTools) | Accessibility audit of each key screen, including contrast and form labels | System (accessibility) | NFR-05 |
| Supabase, Render and Vercel dashboards | Supabase SQL editor to inspect auth.users and table contents after a test; Render log stream as the API request log (5xx count, cold start); usage dashboards for the weekly checks | System, monitoring | NFR-06, NFR-09, NFR-10, NFR-14; TC-67, TC-68, TC-69 |
| GitHub Issues and Projects board | Records each defect as an issue labeled bug, with steps to reproduce, severity, priority and the related test case; tracks test tasks | Defect management | Section 2.7 |
| Test sheets (Google Drive) | The observer records task time and errors during the usability test; testers record manual results with browser, version, operating system and viewport width; the keyboard-only checklist of each key screen and the checklist of screens that show a skill level | Manual system and acceptance tests | NFR-04, NFR-05, NFR-12, NFR-16 |

### 2.9 Test Risks

The test risks are listed in two tables. Table 2.9a lists the risks to the test schedule, staffing and process, and Table 2.9b the technical risks that could stop a test from running or make its result wrong. Both add to the project risks R1-R7 in PA1 Section 5 and are reviewed with them in the weekly status report; a risk that occurs becomes an issue with an owner and a due date.

**Table 2.9a - Test management risks**

| Risk | Mitigation |
| --- | --- |
| TM1 - Late feature code. Feature code arrives late (PA1 R1), leaving only 04/12-06/12 for the test runs. | Integration tests and E2E scripts are written from 26/11 against the API contract (the FastAPI OpenAPI document, PA3), and each feature is tested in the system test environment as soon as its pull request is merged. Contingency: High-priority test cases run first, F10 is tested only if it is built, and test cases that could not be run are listed in the PA5 test report. Owner: Phúc. |
| TM2 - Late defects. Defects found on 05/12-06/12 leave no time to fix and retest them before 08/12. | Defects are triaged daily from 04/12, P1 defects are fixed within 24 hours, and the automated suite runs again after each group of fixes (Section 2.7). Contingency: open Medium and Low defects are listed as known issues in the PA5 test report; an open Critical or High defect blocks the PA5 gate, and the backup developer joins the fix (PA1 R1). Owner: Minh. |
| TM3 - Tester unavailable. A tester is unavailable during the test window (PA1 R2). | Loan takes over Phúc's runs (F01, F02, F06, F09), none of which she implements. Linh's runs are split so that nobody tests a feature they implemented: Minh runs the cases of F03-F05, F07 and F08, and Loan those of F01, F02, F06 and F09. The test case specifications give enough detail for another member to run them. Contingency: the PM reassigns the runs at the next meeting while keeping the cross-testing rule. Owner: Linh. |
| TM4 - Requirement changes. Requirements change after the PA2 baseline (PA1 R7), so expected results become wrong. | Expected results are taken only from the PA2 baseline with the PA3 Section 8 changes. Any change follows the change process in PA1 Section 4.1, and the traceability matrix (Section 5) shows which test cases to update. Contingency: the affected test cases are updated and run again before the PA5 gate. Owner: Loan. |
| TM5 - New test tools. The team has little experience with Playwright and Locust. | Linh starts with the two required use cases × two scenarios, and Minh tries the Locust scripts on the local stack before TC-67. Minh is also the backup for Playwright. Contingency: a scenario that cannot be automated in time is run manually and recorded on the test sheets, and its automation is finished in the regression cycle. Owner: Linh (Playwright), Minh (Locust). |
| TM6 - Leaked test secrets. Test passwords or the Supabase service-role key leak through test code or CI logs. | Secrets are kept only in GitHub Actions secrets and local .env files, which are never committed (.env.example lists the names only). Test passwords are not written in test documents (Section 2.5), and production keys are not used in CI. Contingency: the leaked key or password is rotated at once and removed from the repository history. Owner: Phúc. |

**Table 2.9b - Technical test risks**

| Risk | Mitigation |
| --- | --- |
| TR1 - Unreliable concurrency tests. On a slow CI runner the parallel requests may be processed one after another, so a missing lock still passes; timeouts may fail the test without a real defect (NFR-08; extends PA1 R3). | All requests are released together after every client is ready. The test checks the database (no overlapping claims, q ≤ a, one cancellation record) as well as the HTTP 409 responses. TC-61 repeats the system test 10 times with a data reset before each run. Contingency: any failure is handled as a defect, not as a flaky test, and is fixed before release. Owner: Phúc. |
| TR2 - Test clock in production. The test-only endpoint that sets the server time is deployed to production, so a user could bypass every time-based rule (NFR-07). | The endpoint is registered only when APP_ENV=test, and production runs with another value. A CI check starts the API with the production configuration and confirms that the endpoint is not registered (TC-13), and the final smoke check on production confirms the same. Contingency: remove the endpoint from the build and redeploy before any other test continues. Owner: Phúc. |
| TR3 - Wrong time zone. CI runners and the hosting servers use UTC, while the rules use Asia/Ho_Chi_Minh (UTC+7), so boundary tests at 05:00, 22:00, start − C or a hold deadline pass or fail for the wrong reason (NFR-07). | Times are stored as timestamptz and evaluated in Asia/Ho_Chi_Minh (PA3 Section 5). Every frozen-clock and test-clock value is given with its time zone, and the CI runners are kept on UTC on purpose, so a missing conversion makes a boundary test fail. Contingency: fix the conversion as a defect and re-run all time-based test cases. Owner: Phúc. |
| TR4 - Test data interference. Data left by an earlier run, or another tester working at the same time, changes the result of a test case (for example, an extra hold or soft lock on date D). | Integration tests roll back their transactions. The reset script reloads the base configuration and scenario data before each system test session (Section 2.5), and sessions are scheduled so that only one tester uses the test project at a time. Contingency: reset the data and re-run the test case before reporting a defect. Owner: Phúc. |
| TR5 - Environment drift. The local Supabase stack used in CI differs from the hosted projects (Auth, Storage or Row Level Security settings), so tests pass in CI but fail in the system test environment or production. | Every environment is built from the same migrations and seed script and runs the same API image (Section 2.5). The versions of the Supabase CLI, Python packages and Playwright browsers are pinned. Before the final PA5 deployment, all automated test cases also run in the system test environment (Section 2.3). Contingency: record the difference as a defect and update the migration or configuration so that all environments match. Owner: Phúc. |
| TR6 - Cold start of the free API. The Render free service sleeps after 15 minutes without traffic and needs about one minute to wake up [2], [3], so the first requests of a session time out or show a high latency (NFR-01, NFR-06; extends PA1 R4). | A health-check request is sent a few minutes before every test session, and Locust starts only after it returns HTTP 200. Requests received while the API spins up are excluded from the NFR-06 ratio, and the cold start itself is measured only in TC-68 (NFR-09). Contingency: re-run the affected test cases when the API is warm; a paid instance is used for a few hours only if limits or restarts persist (PA1 Section 4.6). Owner: Minh. |
| TR7 - Free plan limits. A Supabase free project is paused after one week without activity, the free plan allows only two active projects (production and test) [4], and both APIs share the 750 free Render instance hours per month [2] (NFR-14). | The owner of both Supabase projects keeps no other active free project. Before each session, the tester checks that both projects are active and restores a paused one. The test API runs only during test sessions. Usage is checked weekly, and any value above 80% of a limit is raised as a risk (NFR-14). Contingency: run the automated test cases against the local stack in CI and repeat the system tests when the environment is available again. Owner: Phúc. |
| TR8 - Side effects of tests on production. TC-67, TC-68 and the smoke checks leave test data, use storage or disturb the demo. | Only test accounts are used. The NFR-01 load data set is removed by script right after TC-67, and record counts are compared before and after each session. No load test runs on the demo day. Contingency: delete the leftover rows by test-account ID and recheck the NFR-14 storage figures. Owner: Minh. |
| TR9 - Load-client network. The tester's home network adds latency, so the measured P95 exceeds the NFR-01 or NFR-02 limit although the API is fast enough. | Locust runs on a laptop with a stable connection. Before each run, the tester measures the round-trip time to the API and records it with the client location in the report (Section 2.5). Contingency: repeat the run from another location and report both runs in the PA5 test report. Owner: Minh. |
| TR10 - Missing Apple devices. The team has an iPhone but no Mac, so Safari on macOS cannot be tested by hand, and the iPhone may not be available when the NFR-12 smoke test is scheduled. | Safari on macOS is covered by the Playwright WebKit tests at 1280 and 1920 px on every pull request, and the owner of the iPhone books the iOS smoke test in advance. Contingency: borrow a device from a classmate, or report the untested Safari versions as a deviation in the PA5 test report. Owner: Linh. |

## References

The following web sources were checked on 24 November 2026.

[1] ISTQB, "Certified Tester Foundation Level Syllabus," v4.0.1, Sep. 2024, Section 4.2.3 Decision Table Testing. [Online]. Available: <https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf>

[2] Render, "Deploy for Free," Render Docs. Accessed: Nov. 24, 2026. [Online]. Available: <https://render.com/docs/free>

[3] Render, "From side project to production: scaling your first app." Accessed: Nov. 24, 2026. [Online]. Available: <https://render.com/articles/from-side-project-to-production-scaling-your-first-app>

[4] Supabase, "Pricing." Accessed: Nov. 24, 2026. [Online]. Available: <https://supabase.com/pricing>

[5] Supabase, "Password security," Supabase Docs. Accessed: Nov. 24, 2026. [Online]. Available: <https://supabase.com/docs/guides/auth/password-security>

[6] Supabase, "Supabase CLI," Supabase Docs. Accessed: Nov. 24, 2026. [Online]. Available: <https://supabase.com/docs/guides/local-development/cli/getting-started>

[7] Locust, "What is Locust?," Locust Documentation. Accessed: Nov. 24, 2026. [Online]. Available: <https://docs.locust.io/en/stable/what-is-locust.html>

[8] Microsoft, "Browsers," Playwright Docs. Accessed: Nov. 24, 2026. [Online]. Available: <https://playwright.dev/docs/browsers>

[9] Google, "Lighthouse accessibility score," Chrome for Developers. Accessed: Nov. 24, 2026. [Online]. Available: <https://developer.chrome.com/docs/lighthouse/accessibility/scoring>
