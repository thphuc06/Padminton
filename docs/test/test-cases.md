# Test Cases – Padminton

Team T05 · Source: T05-PA4, Sections 3 (Test Design), 4 (Test Cases) and 5 (Requirements-Test Traceability). The test plan is in [test-plan.md](test-plan.md).

## 3. Test Design

### 3.1 Equivalence Partitions and Boundary Values

**Table 3.1 - Equivalence partitions and boundary values**

| Input | Valid partitions | Invalid partitions | Boundary values | Test cases |
| --- | --- | --- | --- | --- |
| Password (FR-01) | ≥ 8 characters, containing letters and digits | < 8 characters; letters only; digits only | 7, 8 characters | TC-20, TC-21, TC-22, TC-70 |
| Display name (FR-01) | 1-50 characters | empty; > 50 characters | 0, 1, 50, 51 | TC-21, TC-23 |
| Email (FR-01) | valid format, not registered | invalid format; already registered | - | TC-24 |
| Contact phone (FR-01, FR-06) | non-empty | empty | 0, 1 characters | TC-25, TC-26, TC-84 |
| Skill level (FR-02, BR-13) | one of Weak / Below Average / Average / Above Average / Good | not selected | - | TC-25 |
| Post title (FR-30) | 1-100 characters | empty; > 100 characters | 0, 1, 100, 101 | TC-27, TC-28 |
| Post description (FR-30) | 0-500 characters | > 500 characters | 500, 501 | TC-27, TC-28 |
| Post images (BR-17, NFR-03) | 0-3 images, JPG/PNG, ≤ 5,242,880 bytes each | GIF/WebP/PDF; > 5,242,880 bytes; 4th image | 5,242,879 / 5,242,880 / 5,242,881 bytes; 0, 3, 4 images | TC-11, TC-12, TC-29, TC-77 |
| Accepted skill range (BR-13) | lower ≤ upper | lower > upper (e.g. [Above Average, Average]) | [Average, Average], [Above Average, Average] | TC-30 |
| Group skill range, post [Average, Good] (BR-13, FR-39) | lower ≤ upper, inside [Average, Good] | lower > upper; outside the post range | [Average, Average], [Below Average, Average] | TC-58 |
| Host headcount h, recruitment target a (BR-10) | positive integer | 0; negative; non-integer | 0, 1 | TC-28, TC-37 |
| New target a when editing a post (BR-22) | a ≥ q | a < q | a = q − 1, a = q | TC-56, TC-88 |
| Group size k, with r = 2 (BR-11) | integer 1 ≤ k ≤ r | 0; > r; non-integer | 0, 1, 2, 3 | TC-31, TC-79 |
| Join message (FR-39) | 0-200 characters | > 200 characters | 200, 201 | TC-32 |
| Booking headcount p, F03 / external (BR-18) | integer ≥ 1 | 0; non-integer (1.5) | 0, 1 | TC-43 |
| Booking headcount p, F09 (h = 4, q = 2) | p ≥ h + q | p < h + q | 5, 6 | TC-63, TC-86 |
| Booking start time, 18:00 slot (BR-03) | server time < 18:00:00 (start later than server time) | server time ≥ 18:00:00 (start in the past) | server time 17:59:59, 18:00:00 | TC-42 |
| Interval vs operating hours 05:00-22:00 (BR-03) | interval entirely within 05:00-22:00 | starts before 05:00 or ends after 22:00 | valid 05:00-06:00, 21:00-22:00; invalid 04:00-05:00, 21:00-23:00 | TC-42 |
| Hold creation time, 19:00 session (BR-07) | ≤ 12:30:00 (deadline − creation ≥ 30 min) | > 12:30:00 | 12:30:00, 12:30:01 | TC-05 |
| Hold deadline, post created 10:00 on date D (BR-07, H = 48 h) | deadline = min(creation + 48 h, start − 6 h) | deadline later than creation + 48 h or later than start − 6 h | Session 16:00 on D + 2: both terms give 10:00 on D + 2. Session 20:00 on D + 3: deadline 10:00 on D + 2 (48 h term) | TC-04 |
| Hold validity, deadline 13:00:00 (BR-08) | < 13:00:00 | ≥ 13:00:00 | 12:59:59, 13:00:00 | TC-01, TC-54, TC-64 |
| Soft lock validity, created 10:00:00 (BR-20) | < 10:15:00 | ≥ 10:15:00 | 10:14:59, 10:15:00 | TC-01, TC-02 |
| Cancellation time, 18:00 session (BR-06) | ≤ 12:00:00 | > 12:00:00 | 12:00:00, 12:00:01 | TC-01, TC-47, TC-75 |

### 3.2 Decision Tables

Three Must-have business rules combine several conditions, and the order in which the server checks them decides the outcome: direct booking confirmation (F03), booking cancellation (F04) and confirming a court booking from a recruitment post (F09). A wrong decision in any of them would allocate a court twice or let the wrong person change a booking, which the critical design goals DG-01 and DG-03 of PA3 rule out. Each rule is modeled below as a decision table [1]derived from the PA2 business rules and acceptance criteria.

Conditions are listed in the order the server evaluates them (UC-05 step 5, BR-06, BR-15). A rule is decided by the first condition that is not met, so the later conditions of that rule are marked “-”. Each table therefore covers every combination of its conditions exactly once, as the completeness check under each table shows. Every rule (column) is covered by at least one test case in Section 4; rules of the successful flows, including repeated cancellations that return the stored result, are covered by the acceptance test cases.

Notation: Y = true; N = false; - = not evaluated or not applicable; X = action taken; P = Player; A = Administrator; W = web booking; E = external booking. “TC-47 (2)” means run 2 of TC-47. Times are server times in Asia/Ho_Chi_Minh (BR-02); C = 6 hours (PA2 Table 5.3a).

**Table 3.2a - DT-1: Direct booking confirmation (F03)**

*Source: FR-12, FR-13, FR-15; BR-03, BR-04, BR-05, BR-14, BR-15, BR-18; UC-05 (step 5, E1); AC-09, AC-11, AC-12.*

| ID | Condition / action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **C1** | Start time is later than server time | Y | N | Y | Y | Y | Y | Y | Y |
| **C2** | Interval is within operating hours | Y | - | N | Y | Y | Y | Y | Y |
| **C3** | Court is Active | Y | - | - | N | Y | Y | Y | Y |
| **C4** | No overlapping Confirmed booking | Y | - | - | - | N | Y | Y | Y |
| **C5** | No overlapping valid recruitment hold, including the player’s own | Y | - | - | - | - | N | Y | Y |
| **C6** | Headcount is an integer ≥ 1 | Y | - | - | - | - | - | N | Y |
| **C7** | Accepted quote equals the current price | Y | - | - | - | - | - | - | N |
| **A1** | Replace the soft lock with one Confirmed booking | X |  |  |  |  |  |  |  |
| **A2** | Reject - invalid interval |  | X |  |  |  |  |  |  |
| **A3** | Reject - outside operating hours |  |  | X |  |  |  |  |  |
| **A4** | Reject - court suspended |  |  |  | X |  |  |  |  |
| **A5** | Reject - conflict; show the current schedule |  |  |  |  | X | X |  |  |
| **A6** | Reject - invalid headcount |  |  |  |  |  |  | X |  |
| **A7** | Show the new quote for renewed acceptance |  |  |  |  |  |  |  | X |
| **A8** | No booking created; other claims unchanged |  | X | X | X | X | X | X | X |
|  | **Acceptance criteria** | AC-09, AC-11g | AC-11a | AC-11b | AC-11c | AC-11d | AC-11e, AC-12a-c | AC-11f | AC-11h |
|  | **Test cases** | TC-74, TC-43 (2) | TC-42 (1) | TC-42 (2) | TC-50 (1) | TC-42 (3) | TC-40, TC-41 | TC-43 (1) | TC-44 |

Completeness: 1 + 64 + 32 + 16 + 8 + 4 + 2 + 1 = 128 = 2⁷ combinations of C1-C7.

R6 applies even when the hold belongs to the booking player: F03 never converts a hold, and no soft lock is issued (FR-15, AC-12a, AC-12b). Soft-lock expiry and ownership (AC-13, AC-14) are state-based and are tested in TC-45, TC-01 and TC-02. Concurrent requests for the same interval are tested in TC-46 (AC-24) and in TC-07 (NFR-08).

**Table 3.2b - DT-2: Booking cancellation (F04)**

*Source: FR-18, FR-19, FR-20, FR-21; BR-06, BR-21; UC-06; NFR-07, NFR-11; AC-15, AC-16, AC-17.*

| ID | Condition / action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 | R9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **C1** | Caller role | P | P | P | P | P | A | A | A | A |
| **C2** | Booking source | W | W | W | W | E | E | E | E | W |
| **C3** | Caller is the player who created the booking | Y | Y | Y | N | - | - | - | - | - |
| **C4** | Booking is already Canceled | N | N | Y | - | - | N | N | Y | - |
| **C5** | Server time ≤ start time − C | Y | N | - | - | - | Y | N | - | - |
| **A1** | Set Canceled, release the court, record who canceled and when | X |  |  |  |  | X |  |  |  |
| **A2** | Return the stored status and history; no new record |  |  | X |  |  |  |  | X |  |
| **A3** | Reject - cancellation deadline passed |  | X |  |  |  |  | X |  |  |
| **A4** | Reject - Forbidden (HTTP 403) |  |  |  | X | X |  |  |  | X |
| **A5** | Booking, court occupancy and history unchanged |  | X | X | X | X |  | X | X | X |
|  | **Acceptance criteria** | AC-15a | AC-16a | AC-15a (repeat) | AC-16c | AC-16e | AC-15b | AC-16b | AC-15b (repeat) | AC-16d |
|  | **Test cases** | TC-75 (1), TC-49 | TC-47 (1) | TC-75 (1) | TC-48 (1) | TC-48 (3) | TC-75 (2) | TC-47 (2) | TC-75 (2) | TC-48 (2) |

Completeness: 1 + 1 + 2 + 4 + 8 + 2 + 2 + 4 + 8 = 32 = 2⁵ combinations of C1-C5 (C1 and C2 have two values each).

Authorization is checked first, then the Canceled status, then the deadline (BR-06), so an authorized repeat after the deadline still returns the stored result (R3, R8; NFR-07). With C = 6 hours, an 18:00 booking can be canceled until 12:00:00 and is rejected from 12:00:01 (boundary values in Section 3.1). In R1, a booking linked to a recruitment post also changes the post to Court Canceled and Closed and its Pending requests to Invalid (FR-21, TC-49). Unauthenticated calls (HTTP 401) and concurrent cancellations are covered by TC-09 (NFR-11) and TC-08 (NFR-08).

**Table 3.2c - DT-3: Confirm court booking from a recruitment post (F09)**

*Source: FR-47, FR-48, FR-49; BR-05, BR-14, BR-15, BR-18; UC-15; AC-45-AC-48.*

| ID | Condition / action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **C1** | Caller is the host of the post | Y | Y | N | Y | Y | Y | Y | Y |
| **C2** | The hold has already been converted | N | N | - | Y | N | N | N | N |
| **C3** | Server time is before the hold deadline | Y | Y | - | - | N | Y | Y | Y |
| **C4** | Request matches the hold’s court and entire interval | Y | Y | - | - | - | N | Y | Y |
| **C5** | Headcount p ≥ h + q | Y | Y | - | - | - | - | N | Y |
| **C6** | Accepted quote equals the current price | Y | Y | - | - | - | - | - | N |
| **C7** | Court is Active | Y | N | - | - | - | - | - | - |
| **A1** | Replace the hold with one linked booking; post becomes Court Secured | X | X |  |  |  |  |  |  |
| **A2** | Return the existing linked booking |  |  |  | X |  |  |  |  |
| **A3** | Reject - not the host (HTTP 403) |  |  | X |  |  |  |  |  |
| **A4** | Reject - hold expired; post shows Hold Expired |  |  |  |  | X |  |  |  |
| **A5** | Reject - court or interval does not match the hold |  |  |  |  |  | X |  |  |
| **A6** | Reject - invalid headcount |  |  |  |  |  |  | X |  |
| **A7** | Show the new quote for renewed acceptance |  |  |  |  |  |  |  | X |
| **A8** | No new booking; hold deadline unchanged |  |  | X | X | X | X | X | X |
|  | **Acceptance criteria** | AC-45a | AC-45e | AC-45b | AC-46 | AC-47 | AC-45c | AC-45d | AC-48 |
|  | **Test cases** | TC-86 | TC-65 | TC-63 (1) | TC-66 | TC-64 (1) | TC-63 (2) | TC-63 (3) | TC-64 (2) |

Completeness: 1 + 1 + 64 + 32 + 16 + 8 + 4 + 2 = 128 = 2⁷ combinations of C1-C7.

R1 and R2 have the same actions but are kept as separate rules to test the BR-15 exception: a court suspended after the hold was created does not block conversion (BR-14, AC-45e). No rule issues a soft lock (BR-15). The host is authorized before a retry is detected, so a converted hold returns its booking even after the former deadline (PA3 Section 4.2.6). FR-49 also rejects other overlapping occupancy rights; this is not a separate condition because a valid hold already excludes every other active claim on its interval (ADR-003), and a partial or different interval falls under C4.

The three tables contain 25 rules. The 19 rules that end in a rejection, a protected exception or the stored result of a repeated conversion are covered by the system test cases TC-40-TC-44, TC-47-TC-50 and TC-63-TC-66; the 6 rules of the successful flows (AC-09, AC-15 including its repeated requests, and AC-45a) are covered by the acceptance test cases TC-74, TC-75 and TC-86.

## 4. Test Cases

**Table 4 - Notation used in the test cases**

| Symbol | Meaning | Value / formula | Source |
| --- | --- | --- | --- |
| h | Host-group headcount, including the host | positive integer | PA2 §5.3 - BR-10 |
| a | Additional places the host wants to fill | positive integer | PA2 §5.3 - BR-10 |
| q | Total headcount of Approved requests | 0 ≤ q ≤ a | PA2 §5.3 - BR-10 |
| N | Planned total headcount | N = h + a | PA2 §5.3 - BR-10 |
| r | Remaining places | r = a − q | PA2 §5.3 - BR-10 |
| p | Booking headcount; for F09 conversion p ≥ h + q | integer ≥ 1 | PA2 §5.3 - BR-18 |
| C | Cancellation cut-off before start time | 6 hours | PA2 §5.3 - Table 5.3a |
| H / Hmin | Maximum / minimum hold duration | 48 hours / 30 minutes | PA2 §5.3 - Table 5.3a |
| L | Maximum valid holds per host | 2 | PA2 §5.3 - Table 5.3a |
| S | Soft-lock duration | 15 minutes | PA2 §5.3 - Table 5.3a |
| F03 / F09 | Direct booking / Confirm booking from a recruitment post | - | PA2 §5.1 - Functional Requirements (feature groups F03, F09) |

Other IDs (all defined in T05-PA2): FR = functional requirement (§5.1); NFR = non-functional requirement (§5.2); BR = business rule (§5.3); AC = acceptance criterion (§5.4); UC = use case (§7). Screen IDs (G-02, P-03, M-04, …) refer to PA2 §8 Prototype / Mockups. Test accounts are those in Table 2.5c; "server time" means the test clock described in Section 2.5.

### 4.1 List of Test Cases

Test case IDs are reserved in ranges by test level: TC-01-TC-13 unit and integration, TC-20-TC-39 UI, TC-40-TC-69 system and TC-70-TC-89 acceptance. Unused IDs in a range are left free, and TC-14-TC-19 are not used. TC-90 and TC-91 were added in PA5 for the Could-have feature F10, which was built (test plan Table 2.1b); the IDs were agreed in PR #231 (11/12/2026).

**Table 4.1 - List of test cases**

| ID | Title | Req. / use case | Technique | Priority | Automated? |
| --- | --- | --- | --- | --- | --- |
| TC-01 | Verify time-based rules switch at their exact server-time boundaries for cancellation, hold and soft lock | NFR-07; FR-17, FR-18, FR-19, FR-33 / UC-04, UC-05, UC-06 / AC-08, AC-13, AC-15a, AC-16a | BVA | High | Yes |
| TC-02 | Verify the soft-lock expiry stays 10:15:00 when the schedule is read again and the request carries a different client time | NFR-07; FR-16, FR-17 / UC-05 / AC-13; BR-20 | State | High | Yes |
| TC-03 | Verify a repeated cancellation after the deadline returns the stored result without a new cancellation record | NFR-07; FR-20 / UC-06 / AC-15a; BR-06 | DT | Medium | Yes |
| TC-04 | Verify the hold deadline is min(creation + H, start − C) for sessions on date D, D + 2 and D + 3 | FR-31 / UC-08 / AC-26; BR-07 | BVA | High | Yes |
| TC-05 | Verify post creation succeeds at 12:30:00 and fails at 12:30:01 for a 19:00 session | FR-30, FR-31 / UC-08 / AC-27a, AC-27b; BR-07 | BVA | High | Yes |
| TC-06 | Verify the quote sums the slot prices across the 17:00 and 21:00 peak boundaries and does not depend on headcount | FR-11, FR-12 / UC-05 / AC-09; BR-05 | BVA | High | Yes |
| TC-07 | Verify exactly one of 50 concurrent claim requests for the same interval succeeds and the other 49 receive HTTP 409 | NFR-08; FR-12, FR-16, FR-28, FR-31 / UC-05, UC-08, UC-17 / AC-10, AC-24, AC-28; BR-04 | UC-based | High | Yes |
| TC-08 | Verify concurrent cancellations of one booking record exactly one cancellation | NFR-08; FR-20 / UC-06 / AC-15a | UC-based | High | Yes |
| TC-09 | Verify every protected endpoint returns HTTP 401 or 403 as defined in the access-control matrix | NFR-11; FR-05, FR-18, FR-19, FR-40, FR-45 / UC-06, UC-07, UC-10, UC-11, UC-12, UC-15, UC-17, UC-18 / AC-04b, AC-16, AC-42; BR-01, BR-16 | DT | High | Yes |
| TC-10 | Verify protected requests fail when the token is missing, expired or forged, and a role sent in the token or in a profile update is ignored | NFR-11; FR-05, FR-06 / UC-02, UC-13 / AC-04b; BR-01 | EP | High | Yes |
| TC-11 | Verify image upload accepts 5,242,879 and 5,242,880 bytes and rejects 5,242,881 bytes with HTTP 413 | NFR-03; FR-30 / UC-08 / AC-27f; BR-17 | BVA | High | Yes |
| TC-12 | Verify image upload fails for GIF, WebP and PDF files and for a fourth image, and no rejected file remains in storage | NFR-03; FR-30, FR-35 / UC-08, UC-18 / AC-27f; BR-17 | EP | Medium | Yes |
| TC-13 | Verify a change reaches main only through an approved pull request with a passing CI run, and CI fails when a test fails, the business-rule line coverage is below 70%, or the API started with the production configuration exposes the test-clock endpoint | NFR-13, NFR-07 / - | BVA | Medium | Yes |
| TC-20 | Verify registration fails when the password has 7 characters | FR-01 / UC-01 / AC-02c | BVA | High | Yes |
| TC-21 | Verify registration succeeds when the password has exactly 8 characters and the display name has 1 or 50 characters | FR-01 / UC-01 / AC-01 | BVA | High | Yes |
| TC-22 | Verify registration fails when the password has no digits | FR-01 / UC-01 / AC-02d | EP | High | Yes |
| TC-23 | Verify registration fails when the display name is empty or has 51 characters | FR-01 / UC-01 / AC-02e | BVA | Medium | Yes |
| TC-24 | Verify registration fails when the email format is invalid or the email is already registered | FR-01 / UC-01 / AC-02a, AC-02b | EP | Medium | Yes |
| TC-25 | Verify registration fails when no skill level is selected or the phone number is empty | FR-01, FR-02 / UC-01 / AC-02f, AC-02g | EP | Medium | Yes |
| TC-26 | Verify profile update fails when the phone number is empty | FR-06 / UC-13 / AC-52 | EP | Medium | Yes |
| TC-27 | Verify post creation fails when the title is empty or has 101 characters, or the description has 501 characters | FR-30 / UC-08 / AC-27g | BVA | High | Yes |
| TC-28 | Verify post creation succeeds when the title has 1 or 100 characters, the description 500 characters, and h = 4, a = 5 (N = 9, r = 5) | FR-30 / UC-08 / AC-27, AC-27c | BVA | Medium | Yes |
| TC-29 | Verify post creation fails when an image is 6 MB or in GIF format | FR-30 / UC-08 / AC-27f | EP | Medium | No |
| TC-30 | Verify post creation fails when the skill range is [Good, Average] | FR-30 / UC-08 / AC-27e | EP | Medium | Yes |
| TC-31 | Verify join request fails when the group size is 0, 3 or 1.5 | FR-39 / UC-10 / AC-38a | BVA | High | Yes |
| TC-32 | Verify join request message is accepted at 200 and rejected at 201 characters | FR-39 / UC-10 / AC-38g | BVA | Medium | Yes |
| TC-33 | Verify the recruitment board sorts posts by skill in ascending and descending order | FR-38 / UC-09 / AC-35c, AC-35d | EP | High | Yes |
| TC-34 | Verify the board shows only matching posts when filtering by Average and date D | FR-37 / UC-09 / AC-35e | EP | High | Yes |
| TC-35 | Verify the board shows "No matching sessions" when no post matches | FR-38 / UC-09 / AC-36 | UC-based | Medium | Yes |
| TC-36 | Verify slot statuses use text or icons and skill levels are labeled "self-reported" | FR-02, FR-09, NFR-05, NFR-16 / UC-04, UC-09 / AC-07 | UC-based | Medium | No |
| TC-37 | Verify post creation fails when the host headcount or the recruitment target is 0 | FR-30 / UC-08 / AC-27d | BVA | High | Yes |
| TC-38 | Verify Must-have screens have no horizontal scroll at 360, 768, 1280 and 1920 px | NFR-12 / UC-04, UC-05, UC-09 | EP | High | Yes |
| TC-39 | Verify a player can complete a direct booking using the keyboard only | NFR-05 / UC-05 | UC-based | Medium | No |
| TC-40 | Verify direct booking fails when the interval overlaps another player's hold | FR-13, FR-15 / UC-05 / AC-11e, AC-12c | DT | High | Yes |
| TC-41 | Verify direct booking fails when the player books over their own hold | FR-13, FR-15 / UC-05 / AC-12a, AC-12b | DT | High | Yes |
| TC-42 | Verify direct booking fails when the start time has passed, the interval is outside operating hours or it overlaps a Confirmed booking | FR-13 / UC-05 / AC-11a, AC-11b, AC-11d | DT | High | Yes |
| TC-43 | Verify direct booking fails when the headcount is 0 or 1.5 and succeeds when it is 1 or 9 | FR-12 / UC-05 / AC-11f, AC-11g | BVA | Medium | Yes |
| TC-44 | Verify direct booking fails when the price changes after the quote | FR-12, FR-13 / UC-05 / AC-11h | DT | High | Yes |
| TC-45 | Verify booking confirmation fails when another player uses the soft lock | FR-12, FR-16, FR-17 / UC-05 / AC-14 | State | High | Yes |
| TC-46 | Verify the second of two concurrent bookings fails when a player and an administrator claim the same interval | FR-12, FR-16, FR-17, FR-28 / UC-05, UC-17 / AC-24 | UC-based | High | Yes |
| TC-47 | Verify cancellation fails when it is submitted after the deadline (12:00:01 for an 18:00 booking) | FR-18, FR-19 / UC-06 / AC-16a, AC-16b | DT | High | Yes |
| TC-48 | Verify cancellation fails when the caller's role or ownership does not match the booking source | FR-05, FR-18, FR-19 / UC-06 / AC-16c, AC-16d, AC-16e | DT | High | Yes |
| TC-49 | Verify a post becomes Court Canceled and Closed when its linked booking is canceled | FR-21, FR-46 / UC-06 / AC-17 | State | High | Yes |
| TC-50 | Verify new claims fail on a Suspended court and an operating-hour change fails when it invalidates a booking | FR-25, FR-26 / UC-05, UC-07 / AC-11c, AC-19, AC-20 | State | High | Yes |
| TC-51 | Verify external booking entry fails when the interval is occupied or the caller is a player | FR-05, FR-28 / UC-17 / AC-23 | EP | High | Yes |
| TC-52 | Verify access fails when a player calls administrator endpoints or reads another player's phone number | FR-05, FR-27, FR-53 / UC-07, UC-12 / AC-04b, AC-21d, AC-21e | EP | High | Yes |
| TC-53 | Verify access to external-booking customer data fails for guests and players and on the public schedule | FR-05, FR-29, NFR-15 / UC-04, UC-12 / AC-25b, AC-25d | EP | High | Yes |
| TC-54 | Verify join requests and approvals fail when the post's hold has expired | FR-33, FR-42, FR-46 / UC-08, UC-10, UC-11 / AC-29 | State | High | Yes |
| TC-55 | Verify post creation fails when the host already has two valid holds | FR-34 / UC-08 / AC-30 | BVA | High | Yes |
| TC-56 | Verify a post edit fails entirely when it breaks an editing rule | FR-05, FR-35 / UC-18 / AC-32 | EP | High | Yes |
| TC-57 | Verify a Pending request becomes Invalid when the host narrows the skill range | FR-06, FR-35 / UC-18 / AC-33 | State | Medium | Yes |
| TC-58 | Verify a join request fails when the requester's skill or group skill range is outside the post's range | FR-06, FR-39 / UC-10, UC-13 / AC-06, AC-38b | EP | High | Yes |
| TC-59 | Verify a join request fails when the requester is the host, already has a Pending request, was rejected before or the post is Closed | FR-39 / UC-10 / AC-38c, AC-38d, AC-38e, AC-38f | EP | High | Yes |
| TC-60 | Verify approval fails and the request stays Pending when the group size exceeds the remaining places | FR-42 / UC-11 / AC-43 | BVA | High | Yes |
| TC-61 | Verify the second of two concurrent approvals fails when only one place remains | FR-42, FR-43, FR-46, NFR-08 / UC-11 / AC-40 | UC-based | High | Yes |
| TC-62 | Verify access to request details and phone numbers fails for other players, before approval and from the start time | FR-05, FR-40, FR-45, NFR-15 / UC-10, UC-11 / AC-42 | EP | High | Yes |
| TC-63 | Verify hold conversion fails when the caller is not the host, the interval is partial or the headcount is below h + q | FR-49 / UC-15 / AC-45b, AC-45c, AC-45d | DT | High | Yes |
| TC-64 | Verify hold conversion fails when the hold has expired or the price has changed | FR-47, FR-49 / UC-15 / AC-47, AC-48 | DT | High | Yes |
| TC-65 | Verify hold conversion succeeds when the court was suspended after the hold was created | FR-48 / UC-15 / AC-45e | DT | Medium | Yes |
| TC-66 | Verify a repeated hold conversion returns the existing booking instead of creating a second one | FR-48 / UC-15 / AC-46 | DT | High | Yes |
| TC-67 | Verify the schedule, board and write endpoints meet the P95 latency and server-error targets under load | NFR-01, NFR-02, NFR-06 / UC-04-UC-06, UC-08-UC-11, UC-15, UC-17, UC-18 | UC-based | High | Yes |
| TC-68 | Verify the first request after the API sleeps is served within 90 s with a loading state | NFR-09 / UC-04 | UC-based | Medium | No |
| TC-69 | Verify passwords are stored only as bcrypt hashes and never appear in logs or API responses | NFR-10, NFR-15 / UC-01, UC-02 | UC-based | High | Yes |
| TC-70 | Verify registration succeeds when all fields are valid and the password has exactly 8 characters | FR-01, FR-02 / UC-01 / AC-01 | UC-based | High | Yes |
| TC-71 | Verify that a player and an administrator can log in with valid credentials and that an incorrect password shows “Incorrect email or password” without creating a session | FR-03 / UC-02 / AC-03, AC-04a | UC-based | High | Yes |
| TC-72 | Verify logout succeeds when the user then opens My Bookings and must log in again | FR-04 / UC-03 / AC-05 | UC-based | Medium | Yes |
| TC-73 | Verify the court schedule shows exactly one label per slot when a guest views it | FR-07-FR-09 / UC-04 / AC-07 | UC-based | High | Yes |
| TC-74 | Verify direct booking succeeds when the player confirms 16:00-18:00 before the soft lock expires | FR-10-FR-12, FR-14 / UC-05 / AC-09 | UC-based | High | Yes |
| TC-75 | Verify booking cancellation succeeds when it is submitted at exactly 12:00:00 by the owner or an administrator | FR-18, FR-20, FR-29 / UC-06 / AC-15a, AC-15b, AC-25c | BVA | High | Yes |
| TC-76 | Verify court configuration is saved when the administrator adds Court 5 with base and peak prices | FR-22-FR-24 / UC-07 / AC-18 | UC-based | High | Yes |
| TC-77 | Verify post creation succeeds when the player publishes a post with a court hold | FR-30-FR-32 / UC-08 / AC-26 | BVA | High | Yes |
| TC-78 | Verify the recruitment board sorts posts by playing time in ascending and descending order | FR-36-FR-38 / UC-09 / AC-35a, AC-35b | EP | Medium | Yes |
| TC-79 | Verify join request succeeds when a valid group of 2 submits to an open post | FR-39, FR-40 / UC-10 / AC-37 | UC-based | High | Yes |
| TC-80 | Verify request approval succeeds when the approved group fills the post | FR-41-FR-43, FR-45, FR-46 / UC-11 / AC-39, AC-42, AC-44 | UC-based | High | Yes |
| TC-81 | Verify request rejection succeeds when the host rejects a Pending request | FR-41, FR-44 / UC-11 / AC-41 | UC-based | Medium | Yes |
| TC-82 | Verify the administrator schedule shows all records when date D is opened | FR-05, FR-27 / UC-12 / AC-21a | UC-based | Medium | Yes |
| TC-83 | Verify booking details show current contact data and the cancellation history when the administrator opens a web or external booking | FR-20, FR-29, FR-53 / UC-12 / AC-21b, AC-21c, AC-25a | UC-based | Medium | Yes |
| TC-84 | Verify profile update succeeds when the player saves a new contact phone number | FR-06 / UC-13 / AC-51 | UC-based | Medium | Yes |
| TC-85 | Verify interval validation succeeds when the new interval starts exactly when another booking ends | FR-12, FR-13 / UC-14 / A1; BR-03, BR-04 | BVA | High | Yes |
| TC-86 | Verify hold conversion succeeds when the host confirms the exact hold with p = h + q | FR-47-FR-49 / UC-15 / AC-45a | UC-based | High | Yes |
| TC-87 | Verify external booking succeeds when the administrator confirms within the soft-lock deadline | FR-28, FR-29 / UC-17 / AC-22, AC-25e | UC-based | High | Yes |
| TC-88 | Verify post edit succeeds when the host increases the recruitment target | FR-35, FR-46 / UC-18 / AC-31, AC-34 | UC-based | High | Yes |
| TC-89 | Verify first-time users complete a direct booking within 3 minutes with at most one error | NFR-04 / UC-05 | UC-based | Medium | No |
| TC-90 | Verify a player sees an unread notification when their join request is approved, opening it marks it read once, and no other user can view it | FR-50, FR-52 / UC-16 / AC-49 | State | Medium | Yes |
| TC-91 | Verify the hold-expiry warning appears from 30 minutes before the hold deadline and not for a hold already converted into a booking | FR-51 / UC-16 / AC-50 | BVA | Medium | Yes |

### 4.2 Test Case Specifications

#### 4.2.1 Test Case TC-01

| Test case ID | TC-01 |
| --- | --- |
| **Title** | Verify time-based rules switch at their exact server-time boundaries for cancellation, hold and soft lock |
| **Related requirement / use case** | NFR-07; FR-17, FR-18, FR-19, FR-33 / UC-04, UC-05, UC-06 / AC-08, AC-13, AC-15a, AC-16a; BR-06, BR-08, BR-20 |
| **Technique** | BVA (boundaries: cancellation deadline start − C = 12:00:00 / 12:00:01; hold deadline 12:59:59 / 13:00:00; soft-lock expiry 10:14:59 / 10:15:00) |
| **Priority** | High |
| **Pre-conditions** | Integration test (pytest with the FastAPI TestClient) against the local Supabase stack in CI, with the base configuration loaded (Table 2.5d). Clock is replaced by a frozen clock through FastAPI dependency overrides (Section 2.5). Each run loads its own fixture in a transaction that is rolled back afterwards. All times are in Asia/Ho_Chi_Minh; the CI runner stays on UTC (TR3).<br>F1: web booking W1 by Player A on Court 1, 18:00-19:00 on date D, Confirmed, agreed price VND 150,000.<br>F2: Player A's post P with a valid hold on Court 2, 19:00-20:00 on date D, created at 07:00:00 on date D, so the deadline is min(07:00 + 48 h, 19:00 − 6 h) = 13:00:00 on date D.<br>F3: Player A's soft lock L1 for a direct booking on Court 3, 18:00-19:00 on date D + 1, issued at 10:00:00 on date D, so it expires at 10:15:00 on date D. |
| **Test data** | Player A: `playera@padminton.vn`; Player B: `playerb@padminton.vn` (Table 2.5c)<br>Run 1 (F1, 12:00:00): Player A cancels W1.<br>Run 2 (F1, 12:00:01): Player A cancels W1.<br>Run 3 (F2, 12:59:59): a guest reads Court 2's schedule for date D; Player B starts a direct booking for Court 2, 19:00-20:00.<br>Run 4 (F2, 13:00:00): the same requests as Run 3.<br>Run 5 (F3, 10:14:59): a guest reads Court 3's schedule for date D + 1; Player B starts a direct booking for Court 3, 18:00-19:00; Player A confirms L1 with headcount 4 and accepted quote VND 150,000.<br>Run 6 (F3, 10:15:00): a guest reads the schedule; Player A confirms L1 with the same data; Player B starts a direct booking for 18:00-19:00.<br>Runs 2, 4 and 6 are repeated at boundary + 1 s (12:00:02, 13:00:01 and 10:15:01). |
| **Test steps** | 1. Load the fixture of the run and set the frozen clock to the run's time.<br>2. Send the run's requests to the API in the stated order, with Player A's or Player B's token, or without a token for the guest.<br>3. Query court_claims and bookings for the court and interval of the run.<br>4. Roll back, then repeat steps 1-3 for the next run. |
| **Expected result** | Run 1: success; W1 becomes Canceled with canceled_by = Player A and canceled_at = 12:00:00; its claim status is canceled and Court 1, 18:00-19:00 shows Available.<br>Run 2: rejected because the cancellation deadline has passed; W1 stays Confirmed with no canceled_at or canceled_by.<br>Run 3: 19:00-20:00 shows Held (recruitment hold); Player B's request is rejected with HTTP 409 and no soft lock is created.<br>Run 4: 19:00-20:00 shows Available; Player B receives a soft lock; the hold's claim status is expired, post P shows Hold Expired and Closed, and no other claim is active on the interval.<br>Run 5: 18:00-19:00 shows Held (soft lock); Player B is rejected with HTTP 409; Player A's confirmation succeeds and one Confirmed booking of VND 150,000 replaces L1.<br>Run 6: 18:00-19:00 shows Available; Player A's confirmation is rejected because the soft lock has expired, and no booking is created; Player B then receives a new soft lock.<br>The repeats at boundary + 1 s give the same results as Runs 2, 4 and 6. No run needs a background task. |
| **Post-conditions** | Every run is rolled back, so no test data remains. The integration exit criterion requires 0 violations of NFR-07 (Table 2.6). |

#### 4.2.2 Test Case TC-07

| Test case ID | TC-07 |
| --- | --- |
| **Title** | Verify exactly one of 50 concurrent claim requests for the same interval succeeds and the other 49 receive HTTP 409 |
| **Related requirement / use case** | NFR-08; FR-12, FR-16, FR-28, FR-31 / UC-05, UC-08, UC-17 / AC-10, AC-24, AC-28; BR-04 |
| **Technique** | UC-based (UC-05, UC-08 and UC-17 under 50 concurrent requests; NFR-08 test 1) |
| **Priority** | High |
| **Pre-conditions** | Integration test against the local Supabase stack in CI. The requests run in committed transactions on separate database connections, so this test does not use the rolled-back transaction of the other integration tests; the data is reset before each repetition (TR1, TR4). The base configuration is loaded; Court 4 is Active and has no claim on 18:00-19:00 on date D + 1. The fixture creates 46 player accounts, `load01@padminton.vn` to `load46@padminton.vn`, each with no valid hold, and uses Admin 1 and Admin 2. Frozen clock: 10:00:00 on date D, so every soft lock would expire at 10:15:00 on date D and every hold at min(10:00 on D + 2, 12:00 on D + 1) = 12:00:00 on date D + 1. |
| **Test data** | Interval: Court 4, 18:00-19:00 on date D + 1 (peak price VND 150,000).<br>40 direct-booking start requests (soft lock) from load01-load40.<br>6 recruitment-post requests with a hold from load41-load46: title "Concurrency test", h = 2, a = 2, skill range [Average, Good], no image.<br>4 external-booking start requests (soft lock): 2 from Admin 1 and 2 from Admin 2.<br>Repetitions: 10. |
| **Test steps** | 1. Reset the data and load the fixture.<br>2. Prepare the 50 requests with their tokens and hold them at a barrier until all 50 clients are ready.<br>3. Release all requests at the same time and collect the 50 HTTP responses.<br>4. Query court_claims for active claims on Court 4 that overlap [18:00, 19:00) on date D + 1, and run a self-join that returns any two active claims on the same court with overlapping periods.<br>5. Count the saved posts with the title "Concurrency test".<br>6. Repeat steps 1-5 for each repetition. |
| **Expected result** | In every repetition:<br>Step 3: exactly one response is a success (HTTP 2xx), the other 49 are HTTP 409 with a conflict reason, and no HTTP 5xx is returned.<br>Step 4: exactly one active claim exists on the interval; its kind matches the winning request (soft_lock for a booking or external-booking start, temporary_hold for a post) and its owner is the winning principal. The self-join returns 0 rows.<br>Step 5: one post if the winner was a post request, otherwise none. No losing request leaves a post, hold or soft lock.<br>All 50 requests finish before 10:15:00, so the winning claim is still valid when the results are checked. |
| **Post-conditions** | The data is reset. The test passes only if all 10 repetitions pass; any failure is handled as a defect, not as a flaky test (TR1). |

#### 4.2.3 Test Case TC-09

| Test case ID | TC-09 |
| --- | --- |
| **Title** | Verify every protected endpoint returns HTTP 401 or 403 as defined in the access-control matrix |
| **Related requirement / use case** | NFR-11; FR-05, FR-18, FR-19, FR-40, FR-45 / UC-06, UC-07, UC-10, UC-11, UC-12, UC-15, UC-17, UC-18 / AC-04b, AC-16, AC-42; BR-01, BR-16 |
| **Technique** | DT (role × ownership × endpoint) |
| **Priority** | High |
| **Pre-conditions** | Integration test against the local Supabase stack in CI; each cell of the matrix runs in its own rolled-back transaction. The base configuration is loaded. Frozen clock: 10:00:00 on date D.<br>Web booking W1 by Player A on Court 1, 18:00-19:00 on date D.<br>External booking E1 on Court 3, 18:00-19:00 on date D, entered by Admin 1 (source Telephone, customer "Tran Van Nam", contact 0902222333).<br>Player A's post P with a valid hold on Court 2, 19:00-21:00 on date D (h = 4, a = 2), with Pending requests R1 from Player B and R2 from Player D (group size 1 each).<br>Player C is the host of another post P2 on Court 4, 19:00-20:00 on date D. |
| **Test data** | Callers, in this order: Guest (no token) / Player B (applicant on P) / Player C (host of P2 only) / Player A (owner of W1 and host of P) / Admin 2 (did not enter E1). OK = the request passes authorization (2xx, or a business-rule response such as 409, but never 401 or 403).<br>1. Cancel W1: 401 / 403 / 403 / OK / 403<br>2. Cancel E1: 401 / 403 / 403 / 403 / OK<br>3. Read P's request list: 401 / 403 / 403 / OK / 403<br>4. Read R1: 401 / OK / 403 / OK / 403<br>5. Read R2: 401 / 403 / 403 / OK / 403<br>6. Approve or reject R1: 401 / 403 / 403 / OK / 403<br>7. Edit P: 401 / 403 / 403 / OK / 403<br>8. Convert P's hold to a booking (F09): 401 / 403 / 403 / OK / 403<br>9. Start a direct booking on Court 1, 20:00-21:00: 401 / OK / OK / OK / 403<br>10. Create a post with a hold on Court 1, 20:00-21:00: 401 / OK / OK / OK / 403<br>11. Read the administrator schedule for date D: 401 / 403 / 403 / 403 / OK<br>12. Read E1's booking details: 401 / 403 / 403 / 403 / OK<br>13. Start an external booking on Court 1, 20:00-21:00: 401 / 403 / 403 / 403 / OK<br>14. Change the base price or a court's status: 401 / 403 / 403 / 403 / OK<br>15. Read the public schedule, the recruitment board and post P's public details: OK for every caller |
| **Test steps** | 1. Read the FastAPI OpenAPI document and check that every protected endpoint appears in the matrix; an endpoint without a row fails the test.<br>2. For each cell, load the fixtures, send the request with the caller's token (or none) and record the status code.<br>3. For each 401 or 403 cell, compare the affected rows (court_claims, bookings, posts, join requests, prices and courts) with their state before the request.<br>4. Compare all status codes with the expected matrix and report the conformance rate. |
| **Expected result** | Step 1: no protected endpoint is missing from the matrix.<br>Step 3: no 401 or 403 request changes any data, and no 401 or 403 response contains contact data, customer data or request details.<br>Step 4: 100% of the cells match the expected matrix (75 of 75 cells for the 15 operations).<br>Operation 15: no response contains an email address, phone number, customer name or contact (BR-16). |
| **Post-conditions** | All transactions are rolled back. A protected endpoint added in PA5 must get a matrix row before its pull request can pass CI. |

#### 4.2.4 Test Case TC-20

| Test case ID | TC-20 |
| --- | --- |
| **Title** | Verify registration fails when the password has 7 characters |
| **Related requirement / use case** | FR-01 / UC-01 / AC-02c |
| **Technique** | BVA (boundary: 7 / 8 characters) |
| **Priority** | High |
| **Pre-conditions** | The user is not logged in. The email `test20@padminton.vn` is not registered. |
| **Test data** | Display name: Lan Anh; Email: `test20@padminton.vn`; Password: cau1234 (7 characters); Phone: 0901234567; Skill: Average |
| **Test steps** | 1. Open the Sign up page (P-01).<br>2. Enter the test data.<br>3. Click "Sign up". |
| **Expected result** | Registration is rejected. A password error appears beside the password field. No account is created. |
| **Post-conditions** | No account exists for `test20@padminton.vn`. |

#### 4.2.5 Test Case TC-27

| Test case ID | TC-27 |
| --- | --- |
| **Title** | Verify post creation fails when the title is empty or has 101 characters, or the description has 501 characters |
| **Related requirement / use case** | FR-30 / UC-08 / AC-27g |
| **Technique** | BVA (boundary: 0 / 1 and 100 / 101 characters for the title; 500 / 501 characters for the description) |
| **Priority** | High |
| **Pre-conditions** | Player A (`playera@padminton.vn`, Table 2.5c) is logged in and has no valid holds. Court 2, 19:00-21:00 on date D is Available. Server time is 10:00 on date D. |
| **Test data** | h = 4; a = 2; skill range [Average, Good]; no image. Run 1: empty title. Run 2: title of 101 characters. Run 3: valid title, description of 501 characters. |
| **Test steps** | 1. Open Court 2's schedule for date D (G-02) and select 19:00-21:00.<br>2. Click "Create a match" (M-03).<br>3. Enter the test data for one run and click "Publish and hold court".<br>4. Repeat step 3 for the other runs. |
| **Expected result** | All runs are rejected with an error beside the title field (Runs 1-2) or the description field (Run 3). No post or hold is saved. Court 2, 19:00-21:00 stays Available. |
| **Post-conditions** | The player still has 0 valid holds. |

#### 4.2.6 Test Case TC-31

| Test case ID | TC-31 |
| --- | --- |
| **Title** | Verify join request fails when the group size is 0, 3 or 1.5 |
| **Related requirement / use case** | FR-39 / UC-10 / AC-38a |
| **Technique** | BVA (boundary: 0 / 1 and 2 / 3 with r = 2) |
| **Priority** | High |
| **Pre-conditions** | Server time is 10:00 on date D. Player A's post on Court 2, 19:00-21:00 on date D, accepts [Average, Good] and is Recruiting with h = 4, a = 2, q = 0 (r = 2). Player B (`playerb@padminton.vn`, Table 2.5c; skill Average) is logged in and has no request on this post. |
| **Test data** | Run 1: k = 0. Run 2: k = 3. Run 3: k = 1.5. Group skill range and message left empty. |
| **Test steps** | 1. Open the post details (M-02).<br>2. Click "Request to Join".<br>3. Enter k for one run and submit.<br>4. Repeat step 3 for the other runs. |
| **Expected result** | Every run is rejected with a group-size error. No request is created. r remains 2. |
| **Post-conditions** | Player B has no request on the post. |

#### 4.2.7 Test Case TC-33

| Test case ID | TC-33 |
| --- | --- |
| **Title** | Verify the recruitment board sorts posts by skill in ascending and descending order |
| **Related requirement / use case** | FR-38 / UC-09 / AC-35c, AC-35d |
| **Technique** | EP (sort direction: ascending / descending; tie on lowest skill level) |
| **Priority** | High |
| **Pre-conditions** | Server time is 10:00 on date D. Date D has four Recruiting posts: A [Average, Good], Court 1, 18:00-19:00, and C [Above Average, Good], Court 3, 19:00-20:00, hosted by Player A; B [Weak, Average], Court 2, 20:00-21:00, and D [Average, Above Average], Court 4, 17:00-18:00, hosted by Player B (Table 2.5c). The user is not logged in. |
| **Test data** | Sort criterion: Skill. Direction: ascending, then descending. No filters. |
| **Test steps** | 1. Open the recruitment board (M-01).<br>2. Select sort by Skill, ascending.<br>3. Change the direction to descending. |
| **Expected result** | Ascending: B → D → A → C. Descending: C → D → A → B. D is listed before A in both directions because both start at Average and D starts earlier. |
| **Post-conditions** | No post data is changed. |

#### 4.2.8 Test Case TC-40

| Test case ID | TC-40 |
| --- | --- |
| **Title** | Verify direct booking fails when the interval overlaps another player's hold |
| **Related requirement / use case** | FR-13, FR-15 / UC-05 / AC-11e, AC-12c |
| **Technique** | DT (Table 3.2a, rule R6: C5 = N) |
| **Priority** | High |
| **Pre-conditions** | Court 2 is Active. Player A created recruitment post P on Court 2, 19:00-21:00 on date D, at 10:00:00 on date D, so P has a valid hold with deadline 13:00:00 on date D. Player B is logged in and has no booking, hold or soft lock on date D. Server time is 10:30:00 on date D. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (owner of the hold)<br>Player B: `playerb@padminton.vn`<br>Court 2; date D; interval 19:00-21:00; headcount 4 |
| **Test steps** | 1. Log in as Player B.<br>2. Open Court 2's schedule for date D (G-02).<br>3. Select 19:00-21:00 and click "Book now".<br>4. Send the same start-booking request directly to the API with Player B's token.<br>5. Open Court 2's schedule for date D and post P (M-02) again. |
| **Expected result** | Step 3: the slot cannot be booked; the held-slot modal explains that the interval has a recruitment hold, without showing the owner (UC-04 A2).<br>Step 4: the API rejects the request with HTTP 409 and a conflict reason.<br>In both steps no soft lock or booking is created.<br>Step 5: 19:00-21:00 still shows Held (recruitment hold); post P still shows Held with deadline 13:00:00. |
| **Post-conditions** | Player A's hold and its deadline are unchanged. Player B has no booking or soft lock on date D. |

#### 4.2.9 Test Case TC-48

| Test case ID | TC-48 |
| --- | --- |
| **Title** | Verify cancellation fails when the caller's role or ownership does not match the booking source |
| **Related requirement / use case** | FR-05, FR-18, FR-19 / UC-06 / AC-16c, AC-16d, AC-16e |
| **Technique** | DT (Table 3.2b, rules R4, R9 and R5) |
| **Priority** | High |
| **Pre-conditions** | Two Confirmed bookings start at 18:00 on date D: web booking W1 on Court 1, 18:00-19:00, created by Player A; external booking E1 on Court 2, 18:00-19:00, entered by Admin 1 (source Telephone) with customer name “Le Minh Khoa” and contact 0901111222. Player B's profile has the same display name and phone number. Server time is 11:59:59 on date D, before the deadline 12:00:00. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn`<br>Player B: `playerb@padminton.vn` (display name Le Minh Khoa, phone 0901111222)<br>Admin 1: `admin1@padminton.vn`<br>Run 1 (R4): Player B cancels W1.<br>Run 2 (R9): Admin 1 cancels W1.<br>Run 3 (R5): Player B cancels E1. |
| **Test steps** | 1. Log in as Player B and open My bookings (P-04).<br>2. Send a cancellation request for W1's booking ID directly to the API (Run 1).<br>3. Log in as Admin 1, open the schedule for date D (A-05) and open W1's booking details.<br>4. Send a cancellation request for W1 directly to the API with Admin 1's token (Run 2).<br>5. Send a cancellation request for E1 directly to the API with Player B's token (Run 3).<br>6. Reload the schedule for date D (A-05) and open W1 and E1. |
| **Expected result** | Step 1: W1 and E1 are not listed in Player B's bookings.<br>Step 3: W1's details show no Cancel action, because cancellation by an administrator applies only to external bookings.<br>Steps 2, 4 and 5: each request is rejected with HTTP 403 (Forbidden).<br>Step 6: W1 and E1 are still Confirmed and both intervals still show Booked; neither booking has a canceling user or cancellation time. |
| **Post-conditions** | W1 and E1 remain Confirmed with their original creation history and no cancellation history. |

#### 4.2.10 Test Case TC-50

| Test case ID | TC-50 |
| --- | --- |
| **Title** | Verify new claims fail on a Suspended court and an operating-hour change fails when it invalidates a booking |
| **Related requirement / use case** | FR-25, FR-26 / UC-05, UC-07 / AC-11c, AC-19, AC-20 |
| **Technique** | State (Court 1 Active → Suspended → Active); DT (Table 3.2a, rule R4) |
| **Priority** | High |
| **Pre-conditions** | Base configuration is loaded (Section 2.5): Courts 1-4 are Active and the operating hours are 05:00-22:00. On date D + 1, Court 1 has web booking B1 at 18:00-19:00 (Player B, agreed price VND 150,000), web booking B2 at 21:00-22:00 (Player B, agreed price VND 120,000) and recruitment post P by Player A with a valid hold at 20:00-21:00, created at 09:00:00 on date D, so the hold deadline is 14:00:00 on date D + 1. 19:00-20:00 on date D + 1 has no occupancy right. Server time is 10:00:00 on date D. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Admin 1: `admin1@padminton.vn`<br>Player A: `playera@padminton.vn` (host of post P)<br>Player B: `playerb@padminton.vn` (owner of B1 and B2)<br>Player C: `playerc@padminton.vn`<br>Run 1 (Table 3.2a R4, AC-11c): Player C books Court 1, 19:00-20:00 on date D + 1, headcount 4.<br>Run 2 (AC-19): Admin 1 enters an external booking for customer “Tran Van Nam”, source Telephone, Court 1, 19:00-20:00 on date D + 1, headcount 4.<br>Run 3 (AC-19): Player C creates a recruitment post with a hold on Court 1, 19:00-20:00 on date D + 1: title “Evening doubles”, h = 2, a = 2, skill range [Average, Good].<br>Run 4 (AC-20): Admin 1 changes the closing time from 22:00 to 21:00. |
| **Test steps** | 1. Log in as Admin 1, open Court management (A-01) and change Court 1 to Suspended.<br>2. Log in as Player C, open Court 1's schedule for date D + 1 (G-02), select 19:00-20:00 and click "Book now"; then send the same start-booking request directly to the API (Run 1).<br>3. As Admin 1, open the schedule for date D + 1 (A-05), click “Add booking” and submit the Run 2 data.<br>4. As Player C, submit the Run 3 post directly to the API.<br>5. As Admin 1, open the schedule for date D + 1 (A-05) and the details of B1, B2 and post P's hold.<br>6. As Admin 1, change Court 1 back to Active (A-01); as Player C, reload Court 1's schedule for date D + 1 (G-02).<br>7. As Admin 1, open Operating hours (A-03), change the closing time from 22:00 to 21:00 and save (Run 4). |
| **Expected result** | Step 1: Court 1 shows Suspended in A-01. Steps 2-4: 19:00-20:00 shows Unavailable; the booking, the external booking and the post with a hold are each rejected with a reason that the court is suspended, and no soft lock, booking, hold or post is created. Step 5: B1 and B2 are still Confirmed with agreed prices VND 150,000 and VND 120,000; the hold of post P is still valid with deadline 14:00:00 on date D + 1. Step 6: Court 1 shows Active, and 19:00-20:00 shows Available; B1, B2 and the hold of post P are unchanged. Step 7: the change is rejected, and the message identifies the affected booking B2 (Court 1, 21:00-22:00 on date D + 1); the operating hours stay 05:00-22:00 and B2 stays Confirmed. |
| **Post-conditions** | Court 1 is Active and the operating hours are 05:00-22:00. B1, B2 and the hold of post P keep their status, price and deadline. No booking, soft lock, hold or post exists for Court 1, 19:00-20:00 on date D + 1. |

#### 4.2.11 Test Case TC-54

| Test case ID | TC-54 |
| --- | --- |
| **Title** | Verify join requests and approvals fail when the post's hold has expired |
| **Related requirement / use case** | FR-33, FR-42, FR-46 / UC-08, UC-10, UC-11 / AC-29 |
| **Technique** | State (hold Valid → Expired at its deadline; post Held → Hold Expired, Recruiting → Closed) |
| **Priority** | High |
| **Pre-conditions** | Court 2 is Active and has no other claim on 19:00-21:00 on date D. Player A's post P (title “Friday doubles”, h = 4, a = 2, skill range [Average, Good]) was created at 10:00:00 on date D, so its unconverted hold on Court 2, 19:00-21:00 expires at 13:00:00. Request R1 from Player B (group size 1) is Approved, so q = 1 and r = 1. Request R2 from Player C (group size 1) is Pending. Player D (skill Average) has no request on P. Server time is 12:59:59 on date D. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (host)<br>Player B: `playerb@padminton.vn` (R1, Approved)<br>Player C: `playerc@padminton.vn` (R2, Pending)<br>Player D: `playerd@padminton.vn` (new request, group size 1)<br>Server times: 12:59:59 and 13:00:00 on date D |
| **Test steps** | 1. As a guest, open the recruitment board (M-01) and Court 2's schedule for date D (G-02).<br>2. Set the server time to 13:00:00 on date D.<br>3. Log in as Player A, open post P (M-04) and approve R2.<br>4. Log in as Player D, open post P (M-02) and submit a join request for a group of 1.<br>5. As a guest, open the recruitment board and Court 2's schedule for date D again.<br>6. Log in as Player B and open post P. |
| **Expected result** | Step 1: P is listed as Recruiting and 19:00-21:00 shows Held (recruitment hold).<br>Step 3: the approval is rejected; R2 becomes Invalid and q stays 1.<br>Step 4: the request is rejected because the post no longer accepts requests; no request is created.<br>Step 5: P is no longer on the board, and 19:00-21:00 shows Available.<br>Step 6: R1 is still Approved, and P shows Hold Expired and Closed and states that it has no court.<br>No background task is needed for any of these changes. |
| **Post-conditions** | The hold is expired and P is Closed. R1 is Approved, R2 is Invalid, Player D has no request and no booking exists for the interval. |

#### 4.2.12 Test Case TC-61

| Test case ID | TC-61 |
| --- | --- |
| **Title** | Verify the second of two concurrent approvals fails when only one place remains |
| **Related requirement / use case** | FR-42, FR-43, FR-46, NFR-08 / UC-11 / AC-40 |
| **Technique** | UC-based (UC-11 E1 and E3 under concurrent requests) |
| **Priority** | High |
| **Pre-conditions** | Player A's post P has h = 4 and a = 2 and a valid hold (server time 10:30:00 on date D, hold deadline 13:00:00). Request R0 from Player B (group size 1) is Approved, so q = 1 and r = 1. Requests R1 from Player C and R2 from Player D are Pending, each for a group of 1. Player A is logged in in two browser tabs. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (host)<br>Pending requests: R1 (Player C, group size 1) and R2 (Player D, group size 1)<br>Repetitions: 10, with the test data reset before each repetition |
| **Test steps** | 1. Open post P (M-04) in tab 1 and in tab 2.<br>2. Click Approve on R1 in tab 1 and on R2 in tab 2 at the same time; in the automated run, send both approval requests to the API in parallel.<br>3. Reload M-04 in both tabs.<br>4. Repeat steps 1-3 for each repetition. |
| **Expected result** | In every repetition, exactly one of R1 and R2 becomes Approved; q = 2 = a and r = 0, and P becomes Full.<br>The other request becomes Invalid, and its approval returns the current status without adding its group to q.<br>No request is counted twice, q never exceeds a, no HTTP 5xx response occurs and no court booking is created. |
| **Post-conditions** | P is Full with q = 2. One of R1 and R2 is Approved and the other is Invalid; R0 remains Approved. |

#### 4.2.13 Test Case TC-63

| Test case ID | TC-63 |
| --- | --- |
| **Title** | Verify hold conversion fails when the caller is not the host, the interval is partial or the headcount is below h + q |
| **Related requirement / use case** | FR-49 / UC-15 / AC-45b, AC-45c, AC-45d |
| **Technique** | DT (Table 3.2c, rules R3, R6 and R7) |
| **Priority** | High |
| **Pre-conditions** | Player A's post P has a valid hold on Court 2, 19:00-21:00 on date D (created at 10:00:00, deadline 13:00:00), with h = 4 and q = 2 from two Approved requests of group size 1. No other claim exists on Court 2 on date D. Prices: base VND 120,000 and peak VND 150,000 for 17:00-21:00 (AC-18), so the current quote for 19:00-21:00 is VND 300,000. Player B is not the host of P. Server time is 10:30:00 on date D. Server time is set with the test clock of the test environment (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (host)<br>Player B: `playerb@padminton.vn`<br>Run 1 (R3): Player B confirms P's hold for Court 2, 19:00-21:00, headcount 6, accepted quote VND 300,000.<br>Run 2 (R6): Player A confirms Court 2, 19:00-20:00 only, headcount 6, accepted quote VND 150,000.<br>Run 3 (R7): Player A confirms Court 2, 19:00-21:00, headcount 5, accepted quote VND 300,000. |
| **Test steps** | 1. Log in as Player B and send the Run 1 conversion request directly to the API.<br>2. Log in as Player A and send the Run 2 conversion request directly to the API.<br>3. As Player A, open post P (M-04) and click "Confirm court"; change the prefilled headcount 6 to 5, accept the quote and confirm (Run 3).<br>4. Open post P and Court 2's schedule for date D. |
| **Expected result** | Step 1: the request is rejected with HTTP 403 (not the host).<br>Step 2: the request is rejected because the court or interval does not match the hold.<br>Step 3: the confirmation is rejected with a headcount error (at least h + q = 6).<br>In every run, no booking and no soft lock are created.<br>Step 4: P still shows Held with deadline 13:00:00, and 19:00-21:00 still shows Held (recruitment hold). |
| **Post-conditions** | P keeps its valid hold and original deadline. No booking exists on Court 2 on date D. |

#### 4.2.14 Test Case TC-67

| Test case ID | TC-67 |
| --- | --- |
| **Title** | Verify the schedule, board and write endpoints meet the P95 latency and server-error targets under load |
| **Related requirement / use case** | NFR-01, NFR-02, NFR-06 / UC-04-UC-06, UC-08-UC-11, UC-15, UC-17, UC-18 |
| **Technique** | UC-based (requirements-based performance test of NFR-01 and NFR-02, with the NFR-06 error ratio) |
| **Priority** | High |
| **Pre-conditions** | The NFR-01 data set is seeded (6 courts, at least 500 bookings and holds, at least 100 open recruitment posts) on production and on a separate Supabase test project. The Locust scripts are ready (Section 2.5). The production API has been woken by a health-check request that returned HTTP 200. |
| **Test data** | Scenario 1 (NFR-01, production): 10 virtual users, each sending one request every 2 s to the court schedule (G-02) and recruitment board (M-01, with filters and sorting) endpoints; 1-minute ramp-up and 5-minute steady state.<br>Scenario 2 (NFR-02, test project): 5 virtual users per state-changing request type, with the same ramp-up and steady state: soft-lock request, booking confirmation, cancellation, recruitment post with hold, recruitment post edit, join-request submission, join-request decision, external booking entry and hold-to-booking conversion. Each virtual user works on its own free interval or post. |
| **Test steps** | 1. Run Scenario 1 against the production API and export the report.<br>2. For each of the nine request types, reset the test-project data, run Scenario 2 and export the report.<br>3. Read the P95 latency of each endpoint group from the reports.<br>4. Count the HTTP 5xx responses and all requests in the reports and the API request log, excluding requests received while the API was spinning up (NFR-09). |
| **Expected result** | Scenario 1: P95 ≤ 1.0 s for the schedule and board endpoints.<br>Scenario 2: P95 ≤ 2.0 s for every request type.<br>At most 5 HTTP 5xx responses per 1,000 requests. HTTP 409 responses caused by competing requests are valid results: they are included in the latency figures and are not counted as server errors. |
| **Post-conditions** | Scenario 1 only reads production data, and the NFR-01 data set is then removed from production. The test project is reset. The reports are kept for the PA5 test report, where the 5xx ratio of the whole test campaign is calculated (NFR-06). |

#### 4.2.15 Test Case TC-73

| Test case ID | TC-73 |
| --- | --- |
| **Title** | Verify the court schedule shows exactly one label per slot when a guest views it |
| **Related requirement / use case** | FR-07-FR-09 / UC-04 / AC-07 |
| **Technique** | UC-based (one slot per label partition: Available, Held - recruitment hold, Held - soft lock, Booked - web, Booked - external, Unavailable) |
| **Priority** | High |
| **Pre-conditions** | The tester is a guest, not logged in. Server time (test clock, Section 2.5) is 10:30 on date D. Operating hours 05:00-22:00; base price VND 120,000; peak price VND 150,000 for 17:00-21:00. Court 1 is Active. The seed data in the Test data row is loaded. |
| **Test data** | Court 1, date D:<br>09:00-10:00: no claim, slot already past<br>11:00-12:00: no claim<br>14:00-15:00: valid recruitment hold from Player A's post (`playera@padminton.vn`, Table 2.5c)<br>15:00-16:00: valid soft lock from Player B's direct-booking operation (`playerb@padminton.vn`), created 10:25, expires 10:40<br>16:00-17:00: Confirmed web booking by Player C (`playerc@padminton.vn`)<br>17:00-18:00: Confirmed external booking entered by admin1 for customer "Nguyễn Văn An", phone 0901 234 567 |
| **Test steps** | 1. Open the court list (G-01) without logging in.<br>2. Open Court 1 (G-02) and select date D.<br>3. Check the label of each slot in the test data.<br>4. Check the page and the scheduled API response for Court 1, date D for owner or customer data.<br>5. Select the 14:00-15:00 Held slot. |
| **Expected result** | Step 1: Court 1 is listed with its description, address, operating hours and prices.<br>Step 2: the schedule for date D shows times 05:00-22:00, VND 120,000 for base slots and VND 150,000 for 17:00-18:00.<br>Step 3: each slot has exactly one label: 09:00-10:00 Unavailable; 11:00-12:00 Available; 14:00-15:00 Held (recruitment hold); 15:00-16:00 Held (temporary booking lock); 16:00-17:00 Booked; 17:00-18:00 Booked.<br>Step 4: neither the page nor the API response contains Player A, B or C's names or phone numbers, the customer name "Nguyễn Văn An", the phone 0901 234 567, or the entering administrator.<br>Step 5: a modal says the slot is held and cannot be booked; no soft lock is created (UC-04 A2). |
| **Post-conditions** | No data is changed; no new soft lock or booking exists. |

#### 4.2.16 Test Case TC-74

| Test case ID | TC-74 |
| --- | --- |
| **Title** | Verify direct booking succeeds when the player confirms 16:00-18:00 before the soft lock expires |
| **Related requirement / use case** | FR-10-FR-12, FR-14 / UC-05 / AC-09; BR-04, BR-05, BR-20 |
| **Technique** | UC-based |
| **Priority** | High |
| **Pre-conditions** | Player A (`playera@padminton.vn`, Table 2.5c) is logged in. Server time (test clock, Section 2.5) is 10:00 on date D. Court 1 is Active; 16:00-17:00 (VND 120,000) and 17:00-18:00 (peak, VND 150,000) on date D are Available, with no other occupancy right. |
| **Test data** | Court 1; date D; interval 16:00-18:00; headcount = 4 |
| **Test steps** | 1. Open Court 1's schedule for date D (G-02).<br>2. Select 16:00-17:00 and 17:00-18:00, then click "Book now".<br>3. Enter headcount 4 on P-03.<br>4. Check the displayed quote.<br>5. Accept the quote and click "Confirm booking" before 10:15:00.<br>6. Open My Bookings (P-04). |
| **Expected result** | Step 1: 16:00-17:00 shows Available at VND 120,000; 17:00-18:00 shows Available at VND 150,000.<br>Step 2: a soft lock is issued; other users see the slots as Held.<br>Step 3: headcount 4 is accepted with no field error.<br>Step 4: quote = VND 270,000.<br>Step 5: exactly one Confirmed booking is created immediately, with no online-payment step; the soft lock is replaced atomically.<br>Step 6: the booking shows its ID, Court 1, 16:00-18:00, 4 people and VND 270,000. The public schedule shows Booked. |
| **Post-conditions** | One Confirmed booking exists for Court 1, 16:00-18:00; no soft lock remains on the interval. |

#### 4.2.17 Test Case TC-77

| Test case ID | TC-77 |
| --- | --- |
| **Title** | Verify post creation succeeds when the player publishes a post with a court hold |
| **Related requirement / use case** | FR-30-FR-32 / UC-08 / AC-26; BR-07, BR-10 |
| **Technique** | BVA (hold deadline: start − C versus creation + H) |
| **Priority** | High |
| **Pre-conditions** | Each run is independent: test data are reset before every run. Player A (`playera@padminton.vn`, Table 2.5c) is logged in and has no valid holds. Server time (test clock, Section 2.5) is 10:00 on date D. The target court interval is Available. |
| **Test data** | Common: Court 2; h = 4; a = 2; skill range [Average, Good]; title "Friday doubles".<br>Run 1: 19:00-21:00 on date D, no image.<br>Run 2: 19:00-21:00 on date D, one valid JPG ≤ 5 MB.<br>Run 3: 20:00-22:00 on date D + 3, no image. |
| **Test steps** | 1. Reset test data and set the test clock to 10:00 on date D.<br>2. Open Court 2's schedule for the run's date (G-02), select the run's interval and click "Create a match" (M-03).<br>3. Enter the run's test data.<br>4. Click "Publish and hold court".<br>5. Open the post (M-02) and Court 2's schedule.<br>6. Repeat steps 1-5 for the next run. |
| **Expected result** | Step 2: M-03 shows court, date/time, title, description, skill range, h, a and image fields.<br>Step 3: all data are accepted with no field errors.<br>Step 4: the post and hold are created in one atomic operation.<br>Step 5, runs 1 and 2: hold deadline = min(10:00 on D + 48 h, 19:00 on D − 6 h) = 13:00 on D; N = 6; r = 2; the post shows "Held - court not yet booked"; the schedule shows Held.<br>Step 5, run 3: hold deadline = 10:00 on D + 2 (the H = 48-hour limit). |
| **Post-conditions** | After each run, the post is Recruiting and Player A has exactly 1 valid hold (limit L = 2). |

#### 4.2.18 Test Case TC-80

| Test case ID | TC-80 |
| --- | --- |
| **Title** | Verify request approval succeeds when the approved group fills the post |
| **Related requirement / use case** | FR-41-FR-43, FR-45, FR-46 / UC-11 / AC-39, AC-42, AC-44; BR-12, BR-15, BR-16, BR-19 |
| **Technique** | UC-based |
| **Priority** | High |
| **Pre-conditions** | Player A (`playera@padminton.vn`, Table 2.5c), the host, is logged in. Server time (test clock, Section 2.5) is 11:00 on date D. Player A's post is on Court 2, 19:00-21:00 on date D. It has N = 6, h = 4, a = 2, q = 0 (r = 2) and a valid hold until 13:00 on date D. Three Pending requests exist: R1 from Player B (`playerb@padminton.vn`) (2 people), R2 from Player C (`playerc@padminton.vn`) (1 person), R3 from Player D (`playerd@padminton.vn`) (1 person). |
| **Test data** | Approve R1 |
| **Test steps** | 1. Player A opens "Manage match" (M-04).<br>2. Player A approves R1.<br>3. Player A checks the request list and the post status.<br>4. Player C and Player D open My matches (M-05).<br>5. Open Court 2's schedule for date D and check both slots from 19:00 to 21:00.<br>6. Before 19:00, Player A, Player B and Player C open the post (M-02). |
| **Expected result** | Step 1: the list shows R1 (2 people), R2 (1) and R3 (1) as Pending; r = 2.<br>Step 2: R1 becomes Approved; q = 2, r = 0.<br>Step 3: the post becomes Full; R2 and R3 become Invalid.<br>Step 4: Player C and Player D see their requests as Invalid (AC-42a).<br>Step 5: both slots (19:00-20:00 and 20:00-21:00) still show Held. Approving the request does not create a booking.<br>Step 6: Player A sees Player B's contact phone number and Player B sees Player A's; Player C sees neither (AC-42d, AC-42e). |
| **Post-conditions** | The post is Full; the hold is still valid; q = a = 2. |

#### 4.2.19 Test Case TC-85

| Test case ID | TC-85 |
| --- | --- |
| **Title** | Verify interval validation succeeds when the new interval starts exactly when another booking ends |
| **Related requirement / use case** | FR-12, FR-13 / UC-14 (alternative flow A1) / BR-03, BR-04 (UC-14 has no dedicated AC) |
| **Technique** | BVA (boundary: [17:00, 18:00) and [18:00, 19:00)) |
| **Priority** | High |
| **Pre-conditions** | Player A (`playera@padminton.vn`, Table 2.5c) is logged in. Server time (test clock, Section 2.5) is 10:00 on date D. Court 1 is Active. On date D, a Confirmed booking by Player B (`playerb@padminton.vn`) exists for 17:00-18:00; 18:00-19:00 (peak, VND 150,000) has no occupancy right. |
| **Test data** | Court 1; date D; interval 18:00-19:00; headcount = 2 |
| **Test steps** | 1. Open Court 1's schedule for date D (G-02).<br>2. Select 18:00-19:00 and click "Book now".<br>3. Enter headcount 2 on P-03 and check the quote.<br>4. Accept the quote and click "Confirm booking". |
| **Expected result** | Step 1: 17:00-18:00 shows Booked; 18:00-19:00 shows Available.<br>Step 2: UC-14 returns Valid because intervals use [start, end) and do not overlap; a soft lock is issued.<br>Step 3: quote = VND 150,000.<br>Step 4: one Confirmed booking for 18:00-19:00 is created at VND 150,000; the 17:00-18:00 booking is unchanged. |
| **Post-conditions** | Two adjacent Confirmed bookings exist on Court 1 (17:00-18:00 and 18:00-19:00), with no overlap. |

#### 4.2.20 Test Case TC-86

| Test case ID | TC-86 |
| --- | --- |
| **Title** | Verify hold conversion succeeds when the host confirms the exact hold with p = h + q |
| **Related requirement / use case** | FR-47-FR-49 / UC-15 / AC-45a; BR-15, BR-18 |
| **Technique** | UC-based |
| **Priority** | High |
| **Pre-conditions** | Player A (`playera@padminton.vn`, Table 2.5c), the host, is logged in. Server time (test clock, Section 2.5) is 11:00 on date D. Player A has a valid hold on Court 2, 19:00-21:00 on date D (deadline 13:00 on D), with h = 4 and q = 2. Both slots cost VND 150,000 (peak). No other occupancy right exists on the interval. |
| **Test data** | Exact hold interval (Court 2, 19:00-21:00, date D); p = h + q = 6 (prefilled); accept the current quote |
| **Test steps** | 1. Player A opens "Manage match" (M-04) and clicks "Confirm court".<br>2. Check the prefilled headcount and the quote.<br>3. Accept the price and confirm.<br>4. Open the post (M-02) and the public schedule. |
| **Expected result** | Step 1: the Confirm court modal opens for Court 2, 19:00-21:00 on date D.<br>Step 2: p is prefilled as 6; quote = VND 300,000.<br>Step 3: the hold is atomically replaced by exactly one linked booking at VND 300,000; no soft lock is issued.<br>Step 4: the hold status is Converted to Booking; the post shows Court Secured; the schedule shows Booked. |
| **Post-conditions** | One linked Confirmed booking exists (p = 6, VND 300,000); Player A's valid-hold count decreases by 1. |

#### 4.2.21 Test Case TC-90

| Test case ID | TC-90 |
| --- | --- |
| **Title** | Verify a player sees an unread notification when their join request is approved, opening it marks it read once, and no other user can view it |
| **Related requirement / use case** | FR-50, FR-52 / UC-16 / AC-49 |
| **Technique** | State (notification Unread → Read; a second opening keeps the first read time) |
| **Priority** | Medium (F10 is Could-have) |
| **Pre-conditions** | Player A's post P on Court 2, 19:00-21:00 on date D ([Average, Good], h = 4, a = 2, hold deadline 13:00:00) has a Pending request R from Player B (group of 1). No notification exists. Server time is 11:00:00 on date D. Server time is set with the test clock (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (host)<br>Player B: `playerb@padminton.vn` (requester)<br>Player C: `playerc@padminton.vn` (another player)<br>Admin 1: `admin1@padminton.vn`; a guest<br>Server times: 11:00:00, 11:05:00 and 11:10:00 on date D |
| **Test steps** | 1. As Player A, open "Manage match" (M-04) and approve R at 11:00:00.<br>2. As Player B, check the notification bell and open Notifications.<br>3. As Player C, open Notifications, then send a request to open B's notification directly to the API. As Admin 1 and as a guest, read the notification list directly through the API.<br>4. Set the server time to 11:05:00. As Player B, open the notification.<br>5. Set the server time to 11:10:00. As Player B, reload Notifications and open the notification again, also directly through the API. |
| **Expected result** | Step 1: R becomes Approved.<br>Step 2: the bell shows 1 unread notification; the list shows one "request approved" notification for post P, unread, created at 11:00:00.<br>Step 3: Player C has no notification; the request to open B's notification is rejected (HTTP 403 or 404) and returns none of its data; Admin 1 is rejected with HTTP 403 and the guest with HTTP 401. B's notification is still unread.<br>Step 4: the details show post P, Court 2, 19:00-21:00 on date D and a group of 1; the notification becomes read at 11:05:00 and the bell shows no new notification.<br>Step 5: the notification stays read with the read time 11:05:00. |
| **Post-conditions** | Exactly one notification exists, for Player B, read at 11:05:00. R is Approved. |

#### 4.2.22 Test Case TC-91

| Test case ID | TC-91 |
| --- | --- |
| **Title** | Verify the hold-expiry warning appears from 30 minutes before the hold deadline and not for a hold already converted into a booking |
| **Related requirement / use case** | FR-51 / UC-16 / AC-50; BR-08 |
| **Technique** | BVA (warning window W = 30 minutes before a 13:00:00 deadline: 12:29:59 / 12:30:00 / 12:30:01; hold validity 12:59:59 / 13:00:00) |
| **Priority** | Medium (F10 is Could-have) |
| **Pre-conditions** | Player A has two posts on date D, both created at 10:00:00, so both holds expire at 13:00:00: P on Court 2, 19:00-21:00, and Q on Court 3, 19:00-21:00 ([Average, Good], h = 4, a = 2, q = 0). Server time is 12:15:00 on date D. Server time is set with the test clock (Section 2.5). |
| **Test data** | Player A: `playera@padminton.vn` (host of P and Q)<br>Player B: `playerb@padminton.vn` (another player)<br>Server times: 12:15:00, 12:29:59, 12:30:00, 12:30:01, 12:59:59 and 13:00:00 on date D |
| **Test steps** | 1. At 12:15:00, as Player A, open Q's "Manage match" (M-04), click "Confirm court" and confirm the prefilled headcount (p = h + q = 4) and the quoted VND 300,000.<br>2. At 12:29:59, as Player A, open the application (court list, G-01).<br>3. At 12:30:00, as Player A, open the application again.<br>4. Read Player A's hold warnings directly through the API at 12:30:01, 12:59:59 and 13:00:00, and Player B's at 12:30:00. |
| **Expected result** | Step 1: Q's hold is converted into one booking and Q shows Court Secured.<br>Step 2: no hold-expiry warning is shown.<br>Step 3: one "Hold expiring soon" warning is shown, for post P with the deadline 13:00; no warning for Q.<br>Step 4: at 12:30:01 and 12:59:59 the same single warning for P; at 13:00:00 no warning, because the hold has expired; Player B has no warning. No warning needs a background task. |
| **Post-conditions** | Q is Court Secured with one booking; P's hold expired at 13:00:00. No notification is recorded for a warning. |

## 5. Requirements-Test Traceability

**Table 5 - Requirements-test traceability matrix**

| Req. ID | Test cases | Covered? |
| --- | --- | --- |
| FR-01 | TC-20, TC-21, TC-22, TC-23, TC-24, TC-25, TC-70 | Yes |
| FR-02 | TC-25, TC-36, TC-70 | Yes |
| FR-03 | TC-71 | Yes |
| FR-04 | TC-72 | Yes |
| FR-05 | TC-09, TC-10, TC-48, TC-51, TC-52, TC-53, TC-56, TC-62, TC-82 | Yes |
| FR-06 | TC-10, TC-26, TC-57, TC-58, TC-84 | Yes |
| FR-07 | TC-73 | Yes |
| FR-08 | TC-73 | Yes |
| FR-09 | TC-36, TC-73 | Yes |
| FR-10 | TC-74 | Yes |
| FR-11 | TC-06, TC-74 | Yes |
| FR-12 | TC-06, TC-07, TC-43, TC-44, TC-45, TC-46, TC-74, TC-85 | Yes |
| FR-13 | TC-40, TC-41, TC-42, TC-44, TC-85 | Yes |
| FR-14 | TC-74 | Yes |
| FR-15 | TC-40, TC-41 | Yes |
| FR-16 | TC-02, TC-07, TC-45, TC-46 | Yes |
| FR-17 | TC-01, TC-02, TC-45, TC-46 | Yes |
| FR-18 | TC-01, TC-09, TC-47, TC-48, TC-75 | Yes |
| FR-19 | TC-01, TC-09, TC-47, TC-48 | Yes |
| FR-20 | TC-03, TC-08, TC-75, TC-83 | Yes |
| FR-21 | TC-49 | Yes |
| FR-22 | TC-76 | Yes |
| FR-23 | TC-76 | Yes |
| FR-24 | TC-76 | Yes |
| FR-25 | TC-50 | Yes |
| FR-26 | TC-50 | Yes |
| FR-27 | TC-52, TC-82 | Yes |
| FR-28 | TC-07, TC-46, TC-51, TC-87 | Yes |
| FR-29 | TC-53, TC-75, TC-83, TC-87 | Yes |
| FR-30 | TC-05, TC-11, TC-12, TC-27, TC-28, TC-29, TC-30, TC-37, TC-77 | Yes |
| FR-31 | TC-04, TC-05, TC-07, TC-77 | Yes |
| FR-32 | TC-77 | Yes |
| FR-33 | TC-01, TC-54 | Yes |
| FR-34 | TC-55 | Yes |
| FR-35 | TC-12, TC-56, TC-57, TC-88 | Yes |
| FR-36 | TC-78 | Yes |
| FR-37 | TC-34, TC-78 | Yes |
| FR-38 | TC-33, TC-35, TC-78 | Yes |
| FR-39 | TC-31, TC-32, TC-58, TC-59, TC-79 | Yes |
| FR-40 | TC-09, TC-62, TC-79 | Yes |
| FR-41 | TC-80, TC-81 | Yes |
| FR-42 | TC-54, TC-60, TC-61, TC-80 | Yes |
| FR-43 | TC-61, TC-80 | Yes |
| FR-44 | TC-81 | Yes |
| FR-45 | TC-09, TC-62, TC-80 | Yes |
| FR-46 | TC-49, TC-54, TC-61, TC-80, TC-88 | Yes |
| FR-47 | TC-64, TC-86 | Yes |
| FR-48 | TC-65, TC-66, TC-86 | Yes |
| FR-49 | TC-63, TC-64, TC-86 | Yes |
| FR-50 | TC-90 | Yes - Could-have (F10), built in PA5 |
| FR-51 | TC-91 | Yes - Could-have (F10), built in PA5 |
| FR-52 | TC-90 | Yes - Could-have (F10), built in PA5 |
| FR-53 | TC-52, TC-83 | Yes |
| NFR-01 | TC-67 | Yes |
| NFR-02 | TC-67 | Yes |
| NFR-03 | TC-11, TC-12 | Yes |
| NFR-04 | TC-89 | Yes |
| NFR-05 | TC-36, TC-39 | Yes |
| NFR-06 | TC-67 | Yes |
| NFR-07 | TC-01, TC-02, TC-03, TC-13 | Yes |
| NFR-08 | TC-07, TC-08, TC-61 | Yes |
| NFR-09 | TC-68 | Yes |
| NFR-10 | TC-69 | Yes |
| NFR-11 | TC-09, TC-10 | Yes |
| NFR-12 | TC-38 | Yes |
| NFR-13 | TC-13 | Yes |
| NFR-14 | - | Not a test case: checked weekly on the Supabase, Render and Vercel dashboards |
| NFR-15 | TC-53, TC-62, TC-69 | Yes |
| NFR-16 | TC-36 | Yes |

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
