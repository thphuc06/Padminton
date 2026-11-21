# 5 Requirements

## 5.1 Functional Requirements

This section defines Padminton’s functional requirements, organized into feature groups F01–F10 and expressed as “The system shall …” statements. Each requirement has a unique identifier, a MoSCoW priority, and a source reference to support design, implementation, and testing. F01–F09 are Must-have features, and F10 is Could-have.

The requirements distinguish direct court booking through a soft lock (F03), recruitment posts with temporary court holds (F06), and confirmation of a recruitment hold as a booking (F09). Creating a recruitment post or approving participants does not itself confirm a court booking.

The requirements are derived from PA1 §2.1 and §2.4, the operating policies in §5.3 (identified as CS), and the team decisions recorded in §10, including administrator management of external bookings and controlled editing of recruitment posts by their hosts. Detailed permissions and restrictions are specified in the functional requirements and associated business rules, with the corresponding team decisions recorded in §10.

### F01 – Accounts and Authorization

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-01 | The system shall allow guests to create player accounts using a valid, unregistered email address, a display name of 1–50 characters, a password of at least 8 characters containing both letters and digits, and a nonempty contact phone number. The phone number shall be used for booking-related contact and shall not replace email as the login identifier. Public registration shall not grant administrator privileges. | F01 | Must | PA1 §2.4; CS; §10 #17 |
| FR-02 | The system shall require players to select a skill level from the BR-13 scale during registration and clearly state in the interface that skill levels are self-reported and unverified. | F01 | Must | PA1 §2.4 |
| FR-03 | The system shall authenticate users using their email address and password and establish a login session identifying the authenticated account. The system shall determine the user’s application role from server-controlled profile data. Invalid credentials shall not create a session. | F01 | Must | PA1 §2.4, §3.2 |
| FR-04 | The system shall end the session on the current device when the user logs out. | F01 | Must | PA1 §2.4 |
| FR-05 | The system shall check roles and ownership on the server for every protected operation, including direct API calls, and reject unauthorized operations without changing data. | F01 | Must | PA1 §2.4; BR-01 |
| FR-06 | The system shall allow authenticated players to view and update their own contact phone number and self-reported skill level in their profile. The contact phone number shall remain nonempty. A skill-level change shall apply only to join requests submitted after the update; the skill level stored in existing requests shall remain unchanged. | F01 | Must | PA1 §2.1; §10 #5, #17 |

### F02 – Court Information and Availability

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-07 | The system shall allow guests and players to view the court list, descriptions, facility address, operating hours, and price list without logging in. | F02 | Must | PA1 §2.4 |
| FR-08 | The system shall display each court's daily schedule, treating Confirmed bookings (including external bookings), valid recruitment holds, and valid soft locks as unavailable to competing requests. | F02 | Must | PA1 §2.4 |
| FR-09 | The system shall assign each slot exactly one label: Booked if a confirmed booking exists; Held if a valid recruitment hold or soft lock exists, with its claim type (recruitment hold or soft lock); Unavailable if the unoccupied slot is in the past, outside operating hours, or on a Suspended court; otherwise Available if valid. Times use the facility's time zone, and owners are not disclosed publicly. | F02 | Must | PA1 §2.1 |

### F03 – Direct Court Booking

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-10 | The system shall allow players to select a court interval comprising one or more consecutive available slots, enter the headcount, and review a quote before confirmation. | F03 | Must | PA1 §2.4 |
| FR-11 | The system shall calculate the total on the server under BR-05 and display it in VND. | F03 | Must | PA1 §2.4; CS |
| FR-12 | When a player confirms F03, the system shall recheck the court interval through UC-14, verify that the soft lock belongs to the correct operation and caller and is valid, validate the headcount under BR-18 and the accepted price, and, if valid, replace the lock with exactly one Confirmed booking in an atomic operation. | F03 | Must | PA1 §2.4 |
| FR-13 | The system shall reject invalid or conflicting bookings, explain the reason, and display the current schedule; it shall not create partial bookings or change another party's occupancy rights. The operation's soft lock is handled under BR-20. | F03 | Must | PA1 §2.1 |
| FR-14 | The system shall allow players to view their own bookings, including booking ID, court, time, headcount, total, and status. | F03 | Must | PA1 §2.1 |
| FR-15 | The system shall reject F03 if the selected interval overlaps a valid recruitment hold, including the booking player's own hold; it shall neither issue a soft lock nor convert the hold into a booking. Hold conversion belongs exclusively to F09. | F03 | Must | PA1 §2.4; BR-15; §10 #2 |
| FR-16 | The system shall create a soft lock when a player using F03 or an administrator entering an external booking proceeds with an available interval that has passed UC-14; lock expiry follows S in BR-20. Validation and lock issuance are atomic. The lock blocks competing requests and is bound to the specific operation and authenticated principal. | F03 | Must | CS – team decision; BR-20 |
| FR-17 | The system shall evaluate soft locks using server time on every read/write; only the owner may use a valid lock to confirm. On success, the lock is atomically replaced by a booking; on cancellation or expiry, it stops blocking the court. Viewing or refreshing does not extend the lock. | F03 | Must | CS – team decision; BR-20 |

### F04 – Booking Cancellation

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-18 | The system shall allow players to cancel their own Confirmed web bookings, or administrators to cancel Confirmed external bookings, when server time has not passed deadline C under BR-06; administrators shall not cancel player-created web bookings. | F04 | Must | PA1 §2.4; CS – team decision; BR-06/BR -21 |
| FR-19 | The system shall check the role and booking source/owner on the server; it shall reject cancellation of a Confirmed booking after deadline C or outside the two combinations allowed by BR-06, including direct API calls; the booking remains unchanged. | F04 | Must | PA1 §2.4; CS |
| FR-20 | The system shall change a validly canceled booking to Canceled, release court occupancy, and record who canceled it and when in the same atomic operation. After authorization checks, repeated cancellation requests return the stored result without releasing occupancy again or overwriting the original cancellation history; no payment/refund transaction is created. | F04 | Must | PA1 §2.4 |
| FR-21 | When a booking linked to a recruitment post is canceled, the system shall change the post's court status to Court Canceled, stop accepting and approving requests for the post, and display this status to the host and approved participants. It applies to bookings created through F09, because only F09 creates bookings linked to recruitment posts. | F04 | Must | PA1 §2.1; §10 #6 |

### F05 – Court and Price Management

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-22 | The system shall allow administrators to add courts and edit their names, descriptions, and Active/Suspended status; changes must comply with BR-14. | F05 | Must | PA1 §2.4 |
| FR-23 | The system shall allow administrators to set facility opening and closing times applicable every day and generate consecutive Δ slots within operating hours. | F05 | Must | PA1 §2.4; CS |
| FR-24 | The system shall allow administrators to set base and peak-hour prices by time of day so that each slot has exactly one applicable price. | F05 | Must | PA1 §2.4 |
| FR-25 | For Suspended courts, the system shall reject soft-lock issuance, direct/external bookings, and new holds; existing Confirmed bookings and valid holds are preserved under BR-14/BR-15. | F05 | Must | PA1 §2.4; CS |
| FR-26 | The system shall reject changes to operating hours that would invalidate a future Confirmed booking or valid hold and identify the affected court intervals. | F05 | Must | CS (BR-14) |
| FR-27 | The system shall allow administrators to view the facility booking schedule by date and court. The schedule shall show all bookings and their source, customer or booker, headcount, total price, and status. It shall also show the type, owner, and expiry of valid recruitment holds and soft locks. Access to private details shall comply with FR-29. | F05 | Must | PA1 §2.1; §10 #4 |
| FR-28 | The system shall allow administrators to enter bookings received by telephone, at the counter, or through external channels: customer name, optional contact information, source channel, court, date/time, and headcount. After the administrator reviews and confirms the current quote, the system checks the same schedule and rules as web booking and creates a Confirmed booking under BR-21. | F05 | Must | CS – team decision; BR-21 |
| FR-29 | The system shall store external bookings with booking ID, source, customer/optional contact, entering administrator, and server timestamp; cancellation additionally records the canceling administrator and cancellation time while preserving the original history. Only administrators can view this metadata. Confirmed bookings block courts and display Booked; Canceled bookings stop blocking. The public schedule shall not expose customer/contact details or automatically create customer accounts. | F05 | Must | CS – team decision; BR-21 |
| FR-53 | The system shall allow administrators to open booking details from the facility booking schedule. For a web booking, the details shall show the booking owner’s current contact phone number for booking-related contact. Access to external booking details shall comply with FR-29. | F05 | Must | PA1 §2.1; BR-16 |

### F06 – Recruitment Posts with Court Holds

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-30 | The system shall allow players to create recruitment posts specifying a court, time interval, accepted skill range, host-group headcount h, recruitment target a, a required title (1–100 characters), an optional description (at most 500 characters), and accompanying images (BR-17). | F06 | Must | PA1 §2.4 |
| FR-31 | The system shall create a recruitment post and hold on the selected court interval in one atomic operation after the interval passes UC-14; the server calculates the hold deadline under BR-07. | F06 | Must | PA1 §2.4; CS |
| FR-32 | The system shall display the court status, recruitment status (Table 5.3b), hold deadline, planned total headcount N, and remaining places on each recruitment post; when court status is Held, the post must clearly state that the court is not yet booked. | F06 | Must | PA1 §2.1 |
| FR-33 | The system shall treat a hold as invalid as soon as server time reaches its deadline, evaluated on each schedule read or data write without requiring a background task, and apply the consequences in BR-08. | F06 | Must | PA1 §2.1, §3.2; CS |
| FR-34 | The system shall reject a new hold when the host already has L valid holds; viewing or refreshing the post does not change its hold deadline. | F06 | Must | CS (BR-09) |
| FR-35 | The system shall allow hosts to edit the title, description, skill range, h, a, and images of posts that are Recruiting or Full before the playing time, under BR-22. Successful edits must atomically update N, r, and recruitment status while preserving Approved requests and linked bookings, and change to Invalid any Pending request whose stored submission-time skill or group skill range falls outside the new skill range (BR-22); they shall not change the court, playing time, or hold deadline. | F06 | Must | CS – team decision; BR-22 |

### F07 – Recruitment Board Filtering and Sorting

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-36 | The system shall allow guests and players to view a recruitment board containing posts accepting requests (BR-19). | F07 | Must | PA1 §2.4 |
| FR-37 | The system shall filter the recruitment board by skill (the accepted range contains the selected level), date, and start-time range; filters are combined with AND. | F07 | Must | PA1 §2.4 |
| FR-38 | The system shall allow users to sort results by playing start time or skill, ascending or descending. Skill sorting follows BR-13. When no results exist, the system displays an appropriate message. | F07 | Must | PA1 §2.1, §2.4; §10 #16 |

### F08 – Join Requests and Host Review

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-39 | The system shall allow players to submit a join request to a post accepting requests, specifying their group size, an optional skill range for the group (a single level for a group of 1) and an optional message to the host of at most 200 characters, if the request satisfies BR-11 and BR-13. | F08 | Must | PA1 §2.4 |
| FR-40 | The system shall save valid requests as Pending without deducting places and allow requesters to view the current status of their own submitted requests. | F08 | Must | PA1 §2.4 |
| FR-41 | The system shall allow hosts to view requests for their own posts and approve or reject each Pending request. | F08 | Must | PA1 §2.4 |
| FR-42 | The system shall recheck the host, request status, whether the post is accepting requests, and remaining places in the same atomic operation as approval. Failed approval shall neither increase q nor record Approved. Requests still eligible to wait remain Pending; requests that must become invalid under BR-19/BR-22 still change to Invalid and shall not remain Pending merely because approval was rejected. | F08 | Must | PA1 §2.1; CS |
| FR-43 | On successful approval, the system shall change the request to Approved, add the group's headcount to the session exactly once, and update the remaining places; approval does not create a court booking. | F08 | Must | PA1 §2.1 |
| FR-44 | When the host rejects a request, the system shall change it to Rejected without changing the headcount. | F08 | Must | PA1 §2.4 |
| FR-45 | The system shall allow only the host to view the request list for their own post, and each requester to view only their own requests. After a request is approved, the host shall see the requester’s profile contact phone number and the requester shall see the host’s until the playing start time (BR-16). | F08 | Must | PA1 §2.4; BR-16 |
| FR-46 | The system shall automatically change all Pending requests for a post to Invalid when the post becomes Full or Closed (BR-19). | F08 | Must | PA1 §2.1; §10 #7 |

### F09 – Confirm Court Booking from a Recruitment Post

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-47 | The system shall allow hosts to confirm conversion of their own post's valid hold into a linked booking, with headcount prefilled as h + q, after reviewing and accepting the current quote and satisfying BR-18. | F09 | Must | PA1 §2.4 |
| FR-48 | The system shall process F09 under BR-15: verify the host, exact court interval, valid hold, and absence of other occupancy rights; atomically replace the hold with exactly one linked booking without issuing a soft lock. Repeated submissions for a converted hold return the existing booking. | F09 | Must | PA1 §2.4 |
| FR-49 | The system shall reject F09 if the caller does not own the post, the hold has expired, the court/time interval differs from the hold, other occupancy rights overlap, the headcount is invalid, or the new price has not been accepted; it shall create no booking and leave a valid hold unchanged. | F09 | Must | PA1 §2.1, §2.4 |

### F10 – In-App Notifications (Could)

| ID | Requirement | Feature | Priority | Source |
| --- | --- | --- | --- | --- |
| FR-50 | The system shall create in-app notifications for requesters when requests are approved or rejected and for booking owners when bookings are confirmed. | F10 | Could | PA1 §2.4 |
| FR-51 | The system shall display an in-app warning to the host when a valid hold has only W remaining before expiry; the warning is evaluated using server time when the host opens the application, without requiring a background task. | F10 | Could | PA1 §2.4, §3.2; CS |
| FR-52 | The system shall allow users to view their own notifications, distinguish read from unread, and mark notifications as read when opened. | F10 | Could | PA1 §2.4 |

## 5.2 Non-Functional Requirements

| ID | Category | Requirement (measurable) | How it will be verified |
| --- | --- | --- | --- |
| NFR-01 | Product - Speed | On the production deployment, with a warm API and seed data of 6 courts, ≥ 500 bookings and holds, and ≥ 100 open recruitment posts, the court-schedule and recruitment-board endpoints shall respond with a P95 latency ≤ 1.0 s under 10 concurrent users, each sending one request every 2 s (FR-08, FR-09, FR-36–FR-38). | A load-testing tool, selected in the PA4 test plan, runs a script against the production API with a 1-minute ramp-up and a 5-minute steady state. The test passes if P95 in the load-test report is ≤ 1.0 s. Results are attached to the PA5 test report. |
| NFR-02 | Product - Speed | Using the same data set as NFR-01, with 5 concurrent users, each state-changing request shall respond with a P95 latency ≤ 2.0 s: soft-lock request, booking confirmation, cancellation, recruitment post with hold, recruitment post edit, join-request submission, join-request decision, external booking entry and hold-to-booking conversion. Log-in is processed by Supabase Auth outside the API and is not part of this requirement. | One load-test scenario runs per request type, with the same ramp-up and steady-state duration as NFR-01, against a separate Supabase test project seeded with the same data. Test data is reset between runs. The test passes if every request type has P95 ≤ 2.0 s. |
| NFR-03 | Product - Size | Recruitment post images are optional; a post shall have at most three images, each in JPG or PNG format with a size not exceeding the 5 MB (5,242,880 bytes) limit in BR-17. Any other file shall be rejected with HTTP 413 or 415 before it is written to storage (FR-30, FR-35, BR-17, AC-27). An upload beyond the third image of a post shall also be rejected before it is written to storage. | pytest API tests upload files of 5,242,879, 5,242,880 and 5,242,881 bytes, and files in unsupported formats (e.g., GIF, WebP, PDF). A fourth image is also uploaded to a post that already has three. The test passes if valid files are stored, invalid files return the expected code, and no rejected file remains in the storage bucket. |
| NFR-04 | Product - Ease of use | At least 4 of 5 first-time users, without training or help, shall complete a direct court booking, from the court details screen (G-02) to the booking confirmation (P-03), within 3 minutes and with at most one error (FR-10–FR-12). | A moderated usability test runs with 5 participants from outside the team, using pre-created test accounts. The observer records task time and errors on a test sheet, and the results are summarized in the PA5 test report. |
| NFR-05 | Product - Ease of use (Accessibility) | The key screens listed in Section 8 shall conform to WCAG 2.2 Level AA success criteria 1.4.3 Contrast (Minimum), with a contrast ratio ≥ 4.5:1 for normal text; 3.3.2 Labels or Instructions; and 2.1.1 Keyboard [1]. Slot, hold and booking states shall be shown with text or an icon, not color alone. | The Lighthouse accessibility audit in Chrome DevTools runs on each key screen and must report no failed contrast or form-label audits. A tester also completes each screen’s main task using the keyboard only, and the results are recorded in the accessibility checklist. |
| NFR-06 | Product - Reliability | During the PA5 system and acceptance test campaign, the rate of failure occurrence shall not exceed 5 server errors (HTTP 5xx) per 1,000 API requests, excluding requests received while the API is spinning up (NFR-09). | The 5xx count and the total request count are taken from the application’s request log and the load-test reports, exported after each test session. The ratio for the whole campaign is reported in the PA5 test report. |
| NFR-07 | Product - Reliability | All time-based rules shall be evaluated solely against the server clock in the venue time zone (Asia/Ho_Chi_Minh); the browser clock is used only for display. At any time t ≥ expiry, a temporary hold or soft lock shall no longer block its interval and shall not be usable for a booking. An otherwise valid and authorized cancellation of a Confirmed booking shall be accepted at the deadline (start time − C) and rejected after that deadline; for an already Canceled booking, an authorized repeated cancellation request shall return the stored result without reapplying the deadline or creating another cancellation record (BR-02, BR-06–BR-08, BR-20; FR-17, FR-20, FR-33). | pytest unit and API tests freeze the server clock at expiry − 1 s, expiry and expiry + 1 s for holds and soft locks, and at start − C and start − C + 1 s for cancellations. At each point they check availability, a competing request, the confirmation or conversion request and the cancellation result. The tests also repeat an authorized cancellation after the deadline for a booking that was already canceled, and check that the stored result is returned and no additional cancellation record is created. The test passes only with 0 violations. |
| NFR-08 | Product - Robustness | Given an Active court and an initially available future interval that satisfies all applicable booking and hold rules, when 50 otherwise valid and authorized requests concurrently compete for that exact court and interval, exactly one request shall create an occupancy claim and the other 49 shall be rejected with HTTP 409. The requests may include player soft-lock requests, administrator soft-lock requests for external bookings, and player recruitment-hold requests. All requests shall be processed before the winning claim expires or is released. The database shall never contain two overlapping claims (confirmed booking, active hold or active soft lock) (BR-04). When several approvals for the same recruitment post are processed concurrently, the approved headcount q shall never exceed a (BR-10, BR-12); concurrent cancellations of one booking shall record exactly one cancellation (FR-20). | pytest integration tests run in GitHub Actions on every pull request against a test database. Test 1 prepares the court and interval under the stated preconditions and sends 50 parallel requests for the same interval using principals eligible for their requested operations. Before the winning claim expires or is released, the test verifies exactly one success, 49 HTTP 409 responses, and no overlapping claim records. Test 2 approves concurrent join requests whose combined headcount exceeds r and passes if q ≤ a. Test 3 sends parallel cancellations and passes if one cancellation record exists. |
| NFR-09 | Product - Robustness | After the hosting platform spins the API down for inactivity [2], the first request shall be served within 90 s. During the wait, the frontend shall show a loading state instead of an error page, and no committed data shall be lost. | The production API is left idle for 20 minutes. A tester then opens the court schedule, times the first successful response, checks that a loading state is shown, and compares database record counts before and after. |
| NFR-10 | Product - Security | User passwords shall be managed by Supabase Auth and stored only as salted bcrypt hashes with a work factor of at least 10 [3]. No plaintext or reversibly encrypted password shall appear in the database, application logs or API responses (FR-01, FR-03). | After test registrations, auth.users.encrypted_pa ssword is inspected for the bcrypt prefix and a cost of at least 10 (for example, $2a$10$), and the logs and responses are searched for the test passwords. |
| NFR-11 | Product - Security | Every protected endpoint shall return HTTP 401 to unauthenticated requests and HTTP 403 to authenticated users without the required role or ownership, as defined in BR-01 and BR-06. In particular, the administrator cannot cancel a player’s web booking, a player cannot cancel an external booking, and only the host can view the full request list of a recruitment post and approve or reject its requests, while an applicant can view only their own requests (FR-05, FR-18, FR-19, FR-40, FR-45; BR-16). | A pytest access-control matrix test calls every protected endpoint as guest, player, non-owner host, owner host and administrator, including both cancellation cases and an applicant reading their own and another applicant’s request, and compares each status code with the expected matrix. It runs in GitHub Actions and passes only at 100% conformance. |
| NFR-12 | Product - Portability | All Must-have flows (F01–F09) shall work correctly on 4 target browsers (the two latest stable versions of Chrome, Edge, Firefox and Safari) at viewport widths from 360 px to 1920 px, without horizontal scrolling of the page body. | Playwright E2E tests run on Chromium, Firefox and WebKit at widths of 360, 768, 1280 and 1920 px. Because engine runs alone do not cover every named browser version, a manual smoke test is also run on the two latest stable versions of Chrome, Edge, Firefox and Safari, including Safari on iOS. Each result records the browser name and exact version, operating system and viewport width. |
| NFR-13 | Organizational - Development | Every change to the main branch shall be merged through a pull request with at least one approval from a member other than the author and a passing CI run. The business-rule modules (pricing, booking, soft lock, hold, join request, cancellation, external booking) shall reach ≥ 70% line coverage by unit tests. | Branch protection settings are checked and the main branch history is audited for direct or force pushes at each phase gate. The pytest coverage report is generated in GitHub Actions on every pull request. |
| NFR-14 | Organizational - Operational | The production system shall run entirely on free plans with a recurring hosting cost of 0 VND, using ≤ 250 MB of database storage and ≤ 500 MB of file storage (≤ 50% of the Supabase free quotas [4]). An optional paid instance for a few hours on demo day is not a recurring cost. | Usage and billing dashboards of Supabase, Render and Vercel are checked weekly. The figures are recorded in the weekly status report, and any value above 80% of a limit is raised as a risk. |
| NFR-15 | External - Legislative | In compliance with Law No. 91/2025/QH15 on Personal Data Protection [5], the system shall collect only the personal data required for its services: for players, display name, email address, password hash, contact phone number and skill level; for external customers, a name and an optional contact entered by the administrator. Email addresses and password hashes are stored by Supabase Auth in its auth schema; display names, contact phone numbers and skill levels are stored in the application’s profile table. A player’s email address and contact phone number shall be accessible only to the account owner and administrators through authorized operations; after a join request is approved, the host and the approved requester can also see each other’s contact phone number until the playing start time (BR-16). External customers’ names and contact details shall be accessible only to administrators within the system. Password hashes shall never be returned in API responses (FR-01, FR-06, FR-29, FR-45; BR-16, BR-21). | The PA3 data dictionary and the registration, profile and administrator booking-detail screens are reviewed against the permitted fields and access rules. API contract tests verify that players can access their own contact details, administrators can access contact details through authorized operations, and guests or other players cannot retrieve them; the only exception is the host and an approved requester, who see each other’s phone number after approval and until the playing start time; no number is returned at or after the start time. Public schedule, recruitment-board and public recruitment-post responses contain no private contact details, and no API response contains a password hash. |
| NFR-16 | External - Ethical | Every screen that displays a skill level shall label it as “self-reported”, and the system shall not rank, rate or score players (FR-02, FR-06; BR-13). | A checklist review covers each screen that shows a skill level (sign up P-01, profile P-02, recruitment board M-01, post details M-02, host request review M-04), first on the mockups (Section 8) and then on the deployed build. |

## 5.3 Domain Requirements and Business Rules

Table 5.3a is the single source of parameter values: Δ = 60 minutes, C = 6 hours, H = 48 hours, Hmin = 30 minutes, L = 2, W = 30 minutes, and S = 15 minutes. The rules, acceptance criteria, and use cases below use these values consistently.

### Table 5.3a – Policy Parameters

| Symbol | Meaning | Value | Used in |
| --- | --- | --- | --- |
| Δ | Duration of one time slot | 60 minutes | BR-03, FR-23 |
| C | Minimum time before the playing start time by which cancellation must occur | 6 hours | BR-06–BR-07, BR-21, FR-18–FR-19 |
| H | Maximum hold duration, measured from post creation | 48 hours | BR-07 |
| Hmin | Minimum hold duration at post creation | 30 minutes | BR-07 |
| L | Maximum number of valid holds per host | 2 | BR-09, FR-34 |
| W | Warning time before hold expiry (only if F10 is implemented) | 30 minutes | FR-51 |
| S | Soft-lock duration for a booking operation | 15 minutes | BR-20, FR-16–FR-17 |
| – | Hold extension | Not allowed | BR-09 |
| – | Skill scale, lowest to highest | Weak &lt; Below Average &lt; Average &lt; Above Average &lt; Good | BR-13 |

### Business rules

| ID | Rule | Source (policy, law, standard) |
| --- | --- | --- |
| BR-01 | Authorization. Guests view public data and register/log in. Players book courts, create posts, submit requests, and cancel their own bookings; only hosts edit/review their own posts. Administrators manage the facility, view schedules, and enter/cancel external bookings under BR-06/BR-21. Administrators cannot cancel/reschedule player bookings, approve on behalf of hosts, or override other occupancy rights; permissions are checked on the server. | PA1 §2.3, §2.4 |
| BR-02 | Facility scope. The MVP has one facility with multiple courts. All times use Asia/Ho_Chi_Minh; all prices are integers in VND. | PA1 §2.1 |
| BR-03 | Valid court interval. A court interval comprises one or more consecutive Δ slots on the same court and day, entirely within operating hours, on an Active court, with a start time later than server time. Intervals use [start, end), so an interval ending at 18:00 and one starting at 18:00 do not overlap. The difference between opening and closing times is a multiple of Δ. | CS; domain constraint |
| BR-04 | No overlap. An interval on a court may have at most one independent occupancy right: a Confirmed booking, a valid recruitment hold, or a valid soft lock. This applies equally to web and external bookings. Validation and writing are atomic: F03/external booking replaces the operation's own soft lock with a booking; only F09 replaces a recruitment hold with a booking under BR-15. No availability gap or additional independent occupancy right is created. | PA1 §2.1 |
| BR-05 | Pricing. The total equals the sum of the applicable slot prices and does not depend on headcount. The booker or administrator entering an external booking must accept the current quote. A price change before confirmation requires a new quote and renewed acceptance; confirmed bookings retain their total. Payment is made at the counter, outside the system. | PA1 §2.1, §2.4; CS |
| BR-06 | Booking cancellation. Allowed when (a) the player owns the booking they created on the web, or (b) the caller is an administrator and the booking has an external source. For a Confirmed booking, server time must be ≤ start time − C; with C = 6 hours, an 18:00 session can be canceled through 12:00:00 and is rejected from 12:00:01. The administrator need not be the one who entered the external booking, but cannot cancel player bookings. Check authorization first; if already Canceled, return the stored status/history without reapplying the deadline or overwriting the original cancellation. Cancellation, court release, and recording who canceled and when are atomic. Canceled bookings stop blocking courts; subsequent schedule status follows FR-09 and is not automatically Available if the court is invalid or another occupancy right exists. No online payments/refunds are processed. | PA1 §2.1; CS – team decision; BR-21 |
| BR-07 | Hold deadline. Recruitment holds must pass BR-03/BR-04. Hold deadline = min(creation time + H, start time − C), with H = 48 hours and C = 6 hours. Creation is allowed only if deadline − creation time ≥ Hmin = 30 minutes, meaning no later than 6 hours 30 minutes before playing time. A hold is valid while server time &lt; deadline. The hold deadline cannot pass the cancellation deadline. Soft locks use BR-20, not H or Hmin. | CS; §10 #3 |
| BR-08 | Hold expiry. When server time ≥ hold deadline and the hold has not been converted into a booking, the interval immediately returns to the schedule because validity is evaluated using server time on every read/write without a background task; the post's court status becomes Hold Expired and recruitment status becomes Closed (BR-19). Approved requests remain stored, but the post clearly states that it has no court. Converted holds are unaffected by their former deadlines. | PA1 §2.1, §3.2; CS |
| BR-09 | Hold limit and reopening posts. Each host may have at most L valid holds. Holds cannot be extended; viewing or refreshing a post does not change its deadline. Closed posts cannot be reopened; to recruit again, the host creates a new post and its court interval is revalidated as a new hold. | PA1 §2.1; CS; §10 #7 |
| BR-10 | Recruitment target. Let h be the host-group headcount (including the host), a the number of additional places the host wants to fill, and q the total headcount of Approved requests. Planned total headcount N = h + a; remaining places r = a − q. h and a are positive integers; 0 ≤ q ≤ a and r ≥ 0 always hold. Approval is limited by the host-defined target a. | PA1 §2.1; CS |
| BR-11 | Request submission conditions. The requester is not the host; the post is accepting requests; group size k is an integer with 1 ≤ k ≤ r at submission; the requester has no Pending or Approved request for this post and has never been rejected on it. Pending requests do not deduct places. | PA1 §2.4; CS |
| BR-12 | Request review. Only the host may decide Pending requests for their own post. Approval succeeds only if the post is accepting requests and k ≤ r at approval; validation and updating q form one atomic operation. Rejection changes only request status. When r reaches 0, the post becomes Full. | PA1 §2.4 |
| BR-13 | Skill. The scale is Weak &lt; Below Average &lt; Average &lt; Above Average &lt; Good; accepted ranges include both endpoints. At submission, the requester's profile skill must fall within the range and is stored with the request. The requester may also state a skill range for the whole group (a single level for a group of 1); if it is left empty, it equals the requester's profile skill. Its lower level cannot be above its upper level, and it must lie within the post's accepted range. The group range is stored with the request and shown to the host; it is self-reported, and actual ability is not verified. Skill-level updates apply only to subsequently submitted requests; existing request skill snapshots remain unchanged (FR-06). When hosts edit the skill range, existing requests are handled under BR-22. Skill sorting uses the lowest level of the accepted range, following this scale and the selected direction; ties are ordered by ascending start time. | PA1 §2.1, §2.4; CS |
| BR-14 | Administrator changes. Operating-hour changes must not invalidate future Confirmed bookings (including external bookings) or valid recruitment holds; conflicting changes are rejected without automatically rescheduling/canceling bookings. Suspension blocks only new occupancy rights; F09 hold conversion remains protected under BR-15. F03/external-booking confirmation from a soft lock must recheck current configuration; the lock does not waive court conditions. New prices apply to quotes generated after saving. Returning a court to Active allows new bookings only on valid available intervals; it does not release existing occupancy rights or restore expired holds. | PA1 §2.1; CS |
| BR-15 | Holds and bookings. Join approval, Full status, and holds are not bookings. F03 books only available intervals through soft locks; it does not convert holds, including the booker's own hold. Only F09 lets hosts convert the exact court and entire interval of a valid hold. The server checks the host, hold deadline, headcount under BR-18, accepted price, and all other occupancy rights. If valid, it atomically replaces the hold with exactly one linked booking, changes the hold to Converted to Booking, and changes the post's court status to Court Secured; no soft lock is issued. Repeated submissions return the existing booking. A court suspended after the hold was created does not block this protected conversion; the wrong court/interval or a partial overlap is rejected. Holds not converted through F09 expire under BR-08. Filling the session does not automatically confirm it, and no online payment is created. | PA1 §2.1, §2.4; §10 #2, #15 |
| BR-16 | Privacy. Public schedules show only status/hold type, without owner accounts, customer names, or contact details. Public recruitment posts show title, description, court, time, skill range, N, r, status, hold deadline, images, and host name. Only hosts see their request lists, including each request's group skill range and message; requesters see only their own requests; F10 notifications are visible only to recipients. Only administrators see external-booking metadata and contact details; these records do not automatically appear in another customer's account or create a customer account. A player's email address and contact phone number are visible only to that player and to administrators through authorized operations, except for the phone-number exception for approved join requests below. Only the player may update their own profile phone number. These contact details shall not appear in public schedules, public recruitment posts, or responses returned to other players, with one exception: after a join request is approved, the host sees the requester’s profile contact phone number and the approved requester sees the host’s. Pending, rejected and invalid requests show no phone number. The two numbers remain visible to these two parties until the playing start time, including when the post becomes Closed because the hold expired or the court was canceled; from the start time they are hidden. | PA1 §2.4; CS |
| BR-17 | Recruitment images. A post may include up to three accompanying images in JPG or PNG format, each no larger than 5 MB (5,242,880 bytes). A post remains valid without an image. | PA1 §3.2, §3.3; CS; §10 #8 |
| BR-18 | Booking headcount. Headcount p is an integer with p ≥ 1 for F03 and external bookings. Only when F09 converts a post-linked hold must p satisfy p ≥ h + q; F09 prefills h + q. If an F09 linked booking already exists, approving more people or editing h so that h + q exceeds p updates p = max(previous p, h + q) in the same operation; the court, time, and agreed price remain unchanged. Without a linked booking, approval/edits update only the post's headcount and do not automatically create a booking. Planned total N and remaining places r follow BR-10. | CS; clarification of booking and recruitment headcounts |
| BR-19 | Post and request lifecycle. A post has recruitment status Recruiting (accepting requests) when all three conditions hold: court status is Held or Court Secured, r &gt; 0, and server time &lt; playing start time. When r = 0, it becomes Full; when court status is Hold Expired or Court Canceled, or playing time has arrived, it becomes Closed. When a post becomes Full or Closed, all Pending requests become Invalid; Approved requests remain as history. These statuses are evaluated using server time on every read/write. Table 5.3b summarizes the statuses. | PA1 §2.1; §10 #7 |
| BR-20 | Soft lock. When a player starts F03 or an administrator enters an external booking on an available interval, the system issues a lock bound to the specific operation and principal; lock expiry = min(creation time + S, start time), where S = 15 minutes. Validation and lock issuance are atomic. When server time ≥ expiry or the operation is canceled, the lock stops blocking the court on reads/writes, without a background task. Only the operation owner may use a valid lock; viewing/refreshing does not extend it. Confirmation rechecks configuration, price, and headcount, then atomically replaces the lock with a booking. Errors create no booking; a valid lock may be reused to accept a revised price within its original deadline. No lock is issued over a valid recruitment hold, including the principal's own hold, or by bypassing Suspended status. F09 converts holds under BR-15 without an additional soft lock. | CS – team decision; §10 #1 |
| BR-21 | External bookings. Only administrators enter telephone/counter/other-channel bookings with a nonempty customer name, source, court, time interval, headcount, and optional contact information; a customer account is not required. They use soft locks, UC-14, BR-05, and BR-18 as web bookings do; they cannot convert player holds or override other occupancy rights. Store the entering administrator and server timestamp; commit to the customer only after successful confirmation, as a telephone call has no automatic priority. After confirmation, administrators may cancel external bookings through UC-06 under the same deadline C in BR-06; record who canceled and when and preserve the original history. Canceling an unconfirmed operation only releases the soft lock and is not booking cancellation. This adds no permission to cancel/reschedule player bookings or process online payments/refunds. | CS – team decision; §10 #1 |
| BR-22 | Editing recruitment posts. Only the host may edit a post when it is Recruiting or Full, its court is under a valid hold or Court Secured, and playing time has not arrived. The title, description, skill range, h, a, and images may change under BR-10/13/17; a ≥ q is required and Approved participants cannot be removed. The host, court, playing time, hold deadline, and agreed booking price cannot change; Closed posts cannot be reopened. Update r = a − q and status atomically: r = 0 means Full, r &gt; 0 means Recruiting. Approved requests remain unchanged; Pending requests whose stored submission-time skill or group skill range falls outside the new range become Invalid. On becoming Full, apply FR-46; Invalid requests do not automatically recover when places increase. Update linked-booking headcount under BR-18. | CS – team decision; §10 #1 |

### Table 5.3b – Status Lifecycle

| Entity | Status transition | Condition |
| --- | --- | --- |
| Hold | Valid → Expired | Server time ≥ hold deadline (BR-08) |
| Hold | Valid → Converted to Booking | Host confirms through F09, not through F03 (BR-15) |
| Booking | Confirmed → Canceled | Player cancels their own web booking or administrator cancels an external booking before/at deadline C; record who canceled and when (BR-06) |
| Recruitment post – court status | Held → Court Secured | Hold converted through F09 (BR-15) |
| Recruitment post – court status | Held → Hold Expired | Hold expires (BR-08) |
| Recruitment post – court status | Court Secured → Court Canceled | Linked booking is canceled (FR-21) |
| Recruitment post – recruitment status | Recruiting → Full | Remaining places r = 0 (BR-12) |
| Recruitment post – recruitment status | Recruiting or Full → Closed | Court status is Hold Expired or Court Canceled, or playing time has arrived (BR-19) |
| Join request | Pending → Approved or Rejected | Host approves or rejects (BR-12) |
| Join request | Pending → Invalid | Post becomes Full or Closed (BR-19) |
| Soft lock | Valid → Expired / Released | Deadline min(creation time + S, start time) is reached, or operation is canceled; evaluated using server time (BR-20) |
| Soft lock | Valid → Converted to Booking | Correct principal confirms; lock is atomically replaced (BR-20) |
| External booking | None → Confirmed | Administrator enters and validly confirms; the same conflict-prevention rules apply (BR-21) |
| Recruitment post – recruitment status | Full → Recruiting | Host validly increases places, r &gt; 0; Invalid requests are not restored (BR-22) |
| Join request | Pending → Invalid | Host edits the skill range and the skill or group skill range stored at submission no longer qualifies (BR-22) |

## 5.4 Acceptance Criteria

### F01 – Accounts and Authorization

#### AC-01 (FR-01, FR-02)

Given a guest enters an unregistered email, display name “Lan Anh”, password “caulong1” (exactly 8 characters), a nonempty contact phone number and selects Average skill

When the guest submits registration

Then a player account is created with Average skill and no administrator privileges; the form clearly states that skill is self-reported. The supplied contact phone number is stored in the player's profile.

#### AC-02 (FR-01)

Given a guest submits the registration form

When the data falls into one of the following cases

| # | Submitted data | Expected result |
| --- | --- | --- |
| a | Email already registered | Reject – email already in use |
| b | Invalid email format | Reject – email field error |
| c | 7-character password (“cau1234”) | Reject – password error |
| d | Password without digits (“caulongvui”) | Reject – password error |
| e | Empty display name or a name of 51 characters | Reject – display-name error |
| f | No skill level selected | Reject – skill-level error |
| g | Empty contact phone number | Reject – phone-number field error |

Then in every case, no account is created and an error appears beside the corresponding field.

#### AC-03 (FR-03)

Given a player account and an administrator account with correct login credentials

When each account owner logs in

Then a session is created with the role retrieved from the server; the player reaches the player page and the administrator reaches the administration page.

#### AC-04 (FR-03, FR-05)

Given (a) a user enters an incorrect password; (b) a logged-in player directly calls the court-price editing API

When the request is sent

Then (a) no session is created and the generic message “Incorrect email or password” appears; (b) the server rejects the unauthorized request and the court price remains unchanged.

#### AC-05 (FR-04)

Given a user is logged in

When the user logs out and then opens My Bookings

Then the system requires login again and displays no protected data.

#### AC-06 (FR-06)

Given an Average player has submitted a Pending request to a post accepting [Average, Good]

When the player changes their skill to Weak and then submits a request to another [Average, Good] post

Then the profile stores Weak; the existing request remains Pending; the new request is rejected because the skill is outside the range.

#### AC-51 (FR-06)

Given a logged-in player edits their own profile

When the player saves a nonempty replacement contact phone number

Then the new number is stored and displayed in their profile, while existing join-request skill snapshots remain unchanged.

#### AC-52 (FR-06)

Given a logged-in player edits their own profile

When the player submits an empty contact phone number

Then the update is rejected, a field-specific error is displayed, and the previously saved profile values remain unchanged.

### F02 – Court Information and Availability

#### AC-07 (FR-07–FR-09)

Given a guest is not logged in; on date D, Court 1 has an available slot, a recruitment hold, a valid soft lock, a web booking, an administrator-entered booking, and a slot outside operating hours

When the guest opens Court 1's schedule for date D

Then court information, times, and prices are displayed; each slot has exactly one label: Available, Held, Booked, or Unavailable. Held distinguishes recruitment holds from temporary booking-operation locks; the public schedule does not reveal bookers, customer names, or external-booking contact information.

#### AC-08 (FR-08, FR-09, FR-33)

Given a hold on 19:00–20:00 expires at 13:00:00 (C = 6 hours), the court is Active, and no other occupancy right exists on this interval

When the schedule is viewed at 12:59:59 and then at 13:00:00

Then the first view shows Held; the second shows Available, without requiring a background task to update the hold record.

### F03 – Direct Court Booking

#### AC-09 (FR-10–FR-12, FR-14)

Given Court 1 is available for 16:00–17:00 at VND 120,000 and 17:00–18:00 at the peak price of VND 150,000

When a player starts booking 16:00–18:00, receives a soft lock, enters 4 people, and confirms the quote before the lock expires

Then the quote is VND 270,000; one Confirmed booking is created immediately, without an online-payment step, and appears in My Bookings with its ID, court, time, 4 people, and VND 270,000.

#### AC-10 (FR-12, FR-13)

Given two players both see Court 1's 18:00–19:00 interval as Available

When both request to start booking and complete confirmation with valid data

Then only one receives a valid occupancy right and creates a booking; the other receives a conflict reason and the current schedule. The soft lock does not create an additional booking.

#### AC-11 (FR-10–FR-13)

Given a logged-in player is booking Court 1

When the player confirms under the conditions below

| # | Condition | Expected result |
| --- | --- | --- |
| a | Start time is in the past | Reject – invalid interval |
| b | Interval extends outside operating hours | Reject – outside operating hours |
| c | Court is Suspended | Reject – court suspended |
| d | Overlaps a Confirmed booking | Reject – conflict; refresh schedule |
| e | Overlaps another player's valid hold | Reject – conflict; refresh schedule |
| f | Headcount is 0 or 1.5 | Reject – invalid headcount |
| g | Headcount is 1 or 9 | Accept (positive integer) |
| h | Price changed after the quote | Create no booking; display the new quote for renewed acceptance |

Then in every rejected case, no partial booking is created and other parties' bookings/holds remain unchanged; soft locks are handled under BR-20.

#### AC-12 (FR-12, FR-13, FR-15)

Given A has a valid recruitment hold on Court 2, 19:00–21:00 on date D; each row is an independent scenario

When the following F03 direct-booking requests are submitted, all are rejected because the interval has a hold; no soft lock or booking is created and the hold remains unchanged:

| # | Operation | Expected result |
| --- | --- | --- |
| a | A directly books the exact Court 2 interval, 19:00–21:00 | Reject; owning a hold does not permit conversion through F03 |
| b | A directly books Court 2, 19:00–20:00, partially overlapping the hold | Reject; do not split, release, or partially convert the hold |
| c | Player B directly books Court 2, 19:00–21:00 | Reject; A's hold cannot be taken over |

#### AC-13 (FR-08, FR-09, FR-16, FR-17)

Given an operation obtains a soft lock at 10:00:00 for 18:00–19:00 on date D + 1, with S = 15 minutes and no other occupancy right

When another user reads the schedule at 10:14:59 and then 10:15:00, and the original principal attempts confirmation with the expired lock

Then the first view shows Held – soft lock; the second shows Available if the court remains valid; confirmation with the old lock is rejected. No background task is required, and refreshing does not change the 10:15:00 deadline.

#### AC-14 (FR-12, FR-13, FR-16, FR-17)

Given a valid soft lock belongs to A; each following scenario is independent

When A validly confirms, A cancels the operation, or B attempts to use A's lock

Then valid confirmation atomically replaces the exact soft lock with one booking; cancellation releases the lock without creating a booking; B is rejected and A's lock remains unchanged. A soft lock does not permit booking over or converting a recruitment hold.

### F04 – Booking Cancellation

#### AC-15 (FR-18, FR-20, FR-29)

Given two independent scenarios: (a) A owns a web booking; (b) administrator B has administrator privileges for an external booking entered by another administrator. Each Confirmed booking starts at 18:00, the court is Active, and no other occupancy right exists.

When (a) A or (b) B confirms cancellation at 12:00:00, exactly start time − C = 6 hours, then resubmits the same request later

Then the first cancellation is atomic: the booking becomes Canceled, the court is Available under the given conditions, and the correct canceling user/time is recorded; creation metadata is preserved. The repeated request returns the stored status without overwriting the original cancellation or creating a refund transaction.

#### AC-16 (FR-05, FR-19)

Given a Confirmed booking starts at 18:00; each row is independent. Unless another time is specified, the request arrives at 11:59:59, before the C = 6-hour deadline.

When the principal submits a cancellation request under the following table, including direct API calls

Then every request is rejected; the booking, court occupancy, and cancellation history remain unchanged:

| # | Principal and condition | Expected result |
| --- | --- | --- |
| a | Player who owns the web booking cancels at 12:00:01 | Reject – cancellation deadline passed |
| b | Administrator cancels an external booking at 12:00:01 | Reject – same deadline C, with no administrator exception |
| c | Another player cancels A's web booking | Reject – not the booking owner |
| d | Administrator cancels a player-created web booking | Reject – administrator permission applies only to external bookings |
| e | Player cancels an external booking despite matching the customer's name/contact | Reject – no administrator permission; name/contact does not confer ownership |

#### AC-17 (FR-21)

Given a recruitment post has court status Court Secured, 2 Approved requests, and 1 Pending request

When the host cancels the linked booking before the cancellation deadline

Then the booking becomes Canceled; the post displays Court Canceled and Closed; the Pending request becomes Invalid; the two approved participants see Court Canceled on the post.

### F05 – Court and Price Management

#### AC-18 (FR-22–FR-24)

Given an administrator adds a new court “Court 5” and sets the facility operating hours to 05:00–22:00, the base price to VND 120,000 and a peak price of VND 150,000 for 17:00–21:00

When the administrator saves

Then every court's schedule, including Court 5, has 17 slots of 60 minutes; the four slots from 17:00 to 21:00 cost VND 150,000 and the remaining 13 cost VND 120,000.

#### AC-19 (FR-25)

Given Court 1 has a Confirmed booking at 18:00–19:00 and a valid hold at 20:00–21:00 on date D + 1; 19:00–20:00 is available

When the administrator changes the court to Suspended, users attempt direct/external booking or hold creation on the available interval, and the administrator then returns it to Active while the original hold is still valid

Then while Suspended, 19:00–20:00 is Unavailable and new operations are rejected without issuing a soft lock. Once Active again, this interval is Available. The 18:00–19:00 booking retains its status and agreed price; the 20:00–21:00 hold retains its validity and original deadline; nothing is automatically canceled or overwritten.

#### AC-20 (FR-26)

Given Court 1 has a Confirmed booking at 21:00–22:00 on date D + 1

When the administrator changes closing time from 22:00 to 21:00

Then the change is rejected and the system identifies the affected 21:00–22:00 booking; operating hours and the booking remain unchanged.

#### AC-21 (FR-05, FR-27, FR-29, FR-53)

AC-21a - View the administrator schedule (FR-05, FR-27)

Given date D has two Confirmed web bookings, one Confirmed external booking, one Canceled booking, one valid recruitment hold, and one valid soft lock on independent intervals,

When an administrator opens the booking schedule for date D,

Then all six records are displayed, grouped by court and time. Bookings show ID, source, customer or booker, headcount, total price, and status. Holds and soft locks show type, owner, and expiry.

AC-21b - View the booking owner’s current phone number (FR-53)

Given a player has a web booking and has updated their contact phone number in their profile,

When an administrator opens that booking’s details,

Then the system displays the owner’s updated contact phone number.

AC-21c - View external booking details (FR-29, FR-53)

Given an external booking has a recorded customer name, contact information, entering administrator, and creation time,

When an administrator opens its details,

Then the system displays the recorded customer name, contact information, entering administrator, and creation time.

AC-21d - Reject unauthorized schedule access (FR-05, FR-27)

Given a user is authenticated as a Player,

When the Player attempts to access the administration schedule through a URL or API,

Then access is denied and no administration schedule data is returned.

AC-21e - Protect another player’s contact details (FR-05, FR-53)

Given Player A owns a web booking and Player B is a different player,

When Player B attempts to retrieve Player A’s contact phone number through the booking-detail URL or API,

Then access to that contact information is denied and the phone number is not returned.

#### AC-22 (FR-28, FR-29)

Given an administrator is logged in, Court 1 is available at 18:00–19:00 on date D + 1, and a customer without an account calls to book for 4 people

When the administrator enters the customer name, Telephone source, optional contact, obtains a soft lock, and confirms the quote within its deadline

Then one Confirmed booking is created with its ID, source, entering administrator, and server timestamp; the public schedule shows Booked; the administration schedule includes customer details; no player account or online-payment transaction is created.

#### AC-23 (FR-05, FR-28)

Given the target interval already has a confirmed booking, recruitment hold, or another party's valid soft lock; these scenarios are independent

When an administrator attempts to enter an external booking, or a player directly calls the booking-entry API

Then the requests are rejected for conflict or lack of permission, respectively; existing occupancy rights are neither overwritten nor released, and no booking is created.

#### AC-24 (FR-12, FR-28, FR-16, FR-17)

Given a web player and an administrator entering an external customer's booking select the same available interval

When the two requests compete to obtain a soft lock and complete booking with valid data

Then only one independent occupancy right wins and creates exactly one booking; the other party receives the current schedule and gains no priority from an earlier telephone call.

#### AC-25 (FR-05, FR-20, FR-29, FR-53)

AC-25a - View canceled external booking history (FR-20, FR-29, FR-53)

Given an external booking has recorded customer information, an entering administrator, and a creation time, and has been validly canceled by an administrator under BR-06,

When an administrator opens its details,

Then the system displays the Canceled status, original customer information, entering administrator, creation time, canceling administrator, and cancellation time.

AC-25b - Reject unauthorized access to external booking metadata (FR-05, FR-29)

Given a canceled external booking contains private customer and administrator metadata,

When a Guest or Player attempts to access that metadata through a URL or API,

Then access is denied and the private metadata is not returned.

AC-25c - Release court occupancy after cancellation (FR-20, FR-29)

Given a Confirmed external booking is the only occupancy blocking a future court interval and is validly canceled under BR-06,

When the system evaluates availability for that interval after cancellation,

Then the canceled booking no longer blocks the interval and the interval is available.

AC-25d - Protect private information on the public schedule (FR-29)

Given an external booking has been canceled and retains its customer information and cancellation history,

When a Guest views the public schedule for the corresponding date and court,

Then the public schedule exposes no customer name, contact information, or canceling administrator.

AC-25e - Avoid automatic customer account creation (FR-29)

Given an external booking is entered for a customer who has no player account,

When the booking is saved and subsequently validly canceled,

Then neither operation automatically creates a player account for the customer.

### F06 – Recruitment Posts with Court Holds

#### AC-26 (FR-30–FR-32)

Given at 10:00 on date D, a player with no existing holds selects available Court 2, 19:00–21:00 on date D, h = 4, a = 2, skill range [Average, Good], and the title “Friday doubles”

When the player publishes the post, with or without an image

Then the post and hold are created atomically; hold deadline = min(10:00 on D + 48 hours, 19:00 on D − 6 hours) = 13:00 on D; N = 6, r = 2, and the post states “Held – court not yet booked”. For a session at 20:00 on D + 3 created at 10:00 on D, the hold deadline is 10:00 on D + 2, exactly the H = 48-hour limit.

#### AC-27 (FR-30, FR-31)

Given a player creates a post for Court 2, with a session starting at 19:00 on date D

When the submitted data is as follows

| # | Submitted data | Expected result |
| --- | --- | --- |
| a | Created at 12:30:00 for a 19:00 session (deadline 13:00:00, exactly 30 minutes) | Accept (valid boundary) |
| b | Created at 12:30:01 for a 19:00 session | Reject – less than 30 minutes of hold time remain |
| c | h = 4, a = 5 (N = 9) | Accept; N = 9, r = 5 |
| d | a = 0 or h = 0 | Reject – invalid headcount |
| e | Skill range [Good, Average] | Reject – lower level exceeds upper level |
| f | 6 MB image or GIF format | Reject – invalid image |
| g | Empty title, a 101-character title, or a 501-character description | Reject – title or description error |

Then in every rejected case, no post or hold is saved.

#### AC-28 (FR-13, FR-31)

Given one user starts direct booking and another creates a recruitment post for the same available 19:00–20:00 interval on Court 2

When both operations are submitted simultaneously

Then only one occupancy right is created: the booking operation's soft lock or the recruitment post's hold. If post creation fails, neither the post nor the hold is saved; if a soft lock is obtained, only its owner may complete the booking while it remains valid.

#### AC-29 (FR-33, FR-42, FR-46)

Given the court is Active, a post has an unconverted hold expiring at 13:00:00, one Approved request, and one Pending request

When server time reaches 13:00:00 and the host submits approval, or the data is read

Then the court interval returns to Available; the post displays Hold Expired and Closed and disappears from the recruitment board; the Pending request becomes Invalid; the Approved request remains stored, but the post clearly states that it has no court; all new request submissions or approvals are rejected.

#### AC-30 (FR-34)

Given a host already has 2 valid holds, one expiring at 13:00

When the host creates a third post, then refreshes or edits the image of the post expiring at 13:00

Then the third post is rejected because the 2-hold limit has been reached; refreshing or editing the post does not change the 13:00 deadline.

#### AC-31 (FR-35)

Given a Recruiting post has h = 4, a = 2, q = 1, r = 1; all existing requests meet the new skill range

When the host changes a to 3, replaces the image with a valid image, and saves

Then N = 7, r = 2, and the new image are saved atomically; Approved participants remain unchanged; court, time, hold deadline, and any linked booking's price remain unchanged.

#### AC-32 (FR-05, FR-35)

Given a post exists; each following scenario is independent: the editor is not the host, new a &lt; q, new h = 0, invalid image, court/time change, or the post is Closed

When the edit request is submitted, including direct API calls

Then the entire edit is rejected with the corresponding reason; no partial changes are saved, Approved participants are not removed, and the hold is not extended.

#### AC-33 (FR-06, FR-35)

Given a post accepting [Average, Good] has one Approved participant whose submission-time skill was Average and one Pending request with stored skill Average

When the host changes the range to [Above Average, Good]

Then the Approved participant is retained; the Pending request becomes Invalid and q does not decrease; new requests must meet the new range; prior profile changes do not rewrite skill values stored in requests.

#### AC-34 (FR-46, FR-35)

Given a Full post has h = 4, a = q = 2 and some Invalid requests

When the host increases a to 3 before playing time while the court remains under a valid hold or is booked

Then the post becomes Recruiting with r = 1; Approved participants remain unchanged; Invalid requests do not automatically recover. A Closed post still cannot be reopened through editing.

### F07 – Recruitment Board Filtering and Sorting

#### AC-35 (FR-36–FR-38)

Given date D has four posts accepting requests: A [Average, Good] at 18:00, B [Weak, Average] at 20:00, C [Above Average, Good] at 19:00, and D [Average, Above Average] at 17:00

When a guest selects filters and sorting in each independent scenario in the table

Then results follow the order shown. Skill sorting uses the lowest level of the range; D precedes A in both directions because both start at Average and D starts earlier. Browsing does not change recruitment-post data.

| # | Filters and sorting | Result order |
| --- | --- | --- |
| a | No filters; playing time ascending | D → A → C → B |
| b | No filters; playing time descending | B → C → A → D |
| c | No filters; skill ascending | B → D → A → C |
| d | No filters; skill descending | C → D → A → B |
| e | Filter Average, date D; playing time descending | B → A → D; C is excluded |

#### AC-36 (FR-36, FR-38)

Given all posts on date D are Full, Closed, or do not match the filters

When the user opens the recruitment board filtered to date D

Then no post is displayed as joinable; the page shows “No matching sessions” with an option to clear filters.

### F08 – Join Requests and Host Review

#### AC-37 (FR-39, FR-40)

Given a post accepting [Average, Good] has r = 2; an Above Average player is not the host and has not submitted a request to this post

When the player submits a request for a group of 2 with the group skill range [Average, Above Average] and the message “We play doubles”

Then the request is stored as Pending with its group skill range and message; the requester sees this status; r remains 2. The host sees the group skill range and the message; other players see neither.

#### AC-38 (FR-39)

Given a post accepting [Average, Good] is accepting requests and has r = 2

When a player submits a request under the conditions below

| # | Condition | Expected result |
| --- | --- | --- |
| a | k = 0, k = 3, or k = 1.5 | Reject – invalid headcount |
| b | Requester has Below Average skill, or states a group skill range outside [Average, Good] (e.g. [Below Average, Average]) | Reject – skill outside the range |
| c | Requester is the host | Reject – cannot request to join one's own post |
| d | Requester already has a Pending request for the post | Reject – display existing request |
| e | Requester was previously rejected on this post | Reject – resubmission not allowed |
| f | Post is Closed | Reject – post no longer accepts requests |
| g | k = 1 or k = 2; requester has Average or Good skill; group skill range empty or within [Average, Good]; message empty or 200 characters | Accept (valid boundary) |

Then in every rejected case, no new request is created and r remains unchanged. A message to the host of 201 characters is rejected in the same way, with a message-length error.

#### AC-39 (FR-41–FR-43)

Given a post has N = 6, h = 4, q = 0 (r = 2), a valid hold, and a Pending request for 2 people

When the host approves the request

Then the request becomes Approved; q = 2, r = 0; the post becomes Full; no court booking is created.

#### AC-40 (FR-42, FR-43, FR-46)

Given a post has r = 1 and two Pending requests, each for 1 person

When two approval operations are submitted simultaneously (for example, from two tabs)

Then exactly one request becomes Approved; r = 0 and q does not exceed recruitment target a; the other request becomes Invalid because the post is Full.

#### AC-41 (FR-41, FR-44)

Given the host is viewing a Pending request for 2 people, with r = 2

When the host rejects it

Then the request becomes Rejected; q and r remain unchanged.

#### AC-42 (FR-05, FR-40, FR-45)

Given post P belongs to host A and has a request from player B

When (a) B views their own request; (b) player C opens post P's request list; (c) C directly calls the API to approve B's request ; (d) A approves B's request, then A, B and C open post P; (e) after B's request is approved, P's hold expires before the start time (P becomes Closed), then A and B open post P before the start time and again at the start time

Then (a) B sees their own request status; (b) and (c) are denied for lack of permission and data remains unchanged ; (d) A sees B's profile contact phone number and B sees A's, C sees neither number, and no number is shown before approval; (e) A and B see each other's number before the start time and neither number at the start time.

#### AC-43 (FR-42)

Given a Pending request is for 2 people while r = 1

When the host approves the request

Then approval fails because there are insufficient places; the request remains Pending and q remains unchanged.

#### AC-44 (FR-46)

Given a post has r = 2 and three Pending requests for 2, 1, and 1 people

When the host approves the 2-person request

Then the post becomes Full; the other two Pending requests become Invalid and their requesters see this status.

### F09 – Confirm Court Booking from a Recruitment Post

#### AC-45 (FR-47–FR-49)

Given A has a valid hold on Court 2, 19:00–21:00 on date D, with h = 4 and q = 2 and no other occupancy right. Each row is an independent scenario.

When the principal submits confirmation from the recruitment post through F09 under the following conditions

Then results follow the table; no soft lock is issued for conversion. On rejection, no booking is created and a valid hold remains unchanged:

| # | F09 confirmation condition | Expected result |
| --- | --- | --- |
| a | A confirms the exact hold and accepts the quote, p = h + q = 6 | Atomically replace the hold with exactly one linked booking; hold becomes Converted to Booking, post becomes Court Secured, and schedule shows Booked |
| b | B, who is not the host, submits confirmation for A's hold | Reject – no ownership of the post/hold |
| c | A changes the court or time interval in the request to only part of the hold | Reject – does not match the exact court and entire hold interval |
| d | A submits p &lt; h + q | Reject – invalid headcount |
| e | Court becomes Suspended after A creates a valid hold; A confirms the exact hold before expiry and all other checks pass | Allow conversion under BR-14/BR-15. Atomically replace the valid hold with exactly one linked booking for the same court and entire interval. Set the hold to Converted to Booking and the post to Court Secured. No soft lock or additional independent occupancy right is created. |

#### AC-46 (FR-48)

Given the host submits confirmation twice for the same hold (double-clicks)

When the two requests are processed

Then only one booking is created; the second submission returns that same booking.

#### AC-47 (FR-49)

Given a hold expires at 13:00:00

When the host confirms at 13:00:00

Then confirmation is rejected because the hold has expired; no booking is created; the post displays Hold Expired.

#### AC-48 (FR-47, FR-49)

Given the price of the 19:00 slot changes after the host views the quote

When the host submits confirmation at the old price

Then no booking is created and the system displays the new quote; if the host accepts again while the hold remains valid, confirmation succeeds.

### F10 – In-App Notifications (Could)

#### AC-49 (FR-50, FR-52)

Given player B's request has just been approved

When B opens Notifications

Then B sees an unread notification about the approved request; opening it marks it as read; other users cannot view this notification.

#### AC-50 (FR-51)

Given the host has a valid hold expiring at 13:00:00

When the host opens the application at 12:29:59 and then at 12:30:00

Then no warning appears on the first visit; the second shows “Hold expiring soon”. If the hold has already been converted into a booking, this warning does not appear.
