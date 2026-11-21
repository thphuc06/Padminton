# 6 Use Case Model

## 6.1 Use Case Diagram

![Figure 6.1 – View 1: Accounts and Court Operations](UseCaseDiagram/Padminton_PA2_UseCase-G%C3%B3c%20nh%C3%ACn%201%20-%20T%C3%A0i%20kho%E1%BA%A3n%20v%C3%A0%20nghi%E1%BB%87p%20v%E1%BB%A5%20s%C3%A2n%20%281%29.jpg)

Figure 6.1 – View 1: Accounts and Court Operations

![Figure 6.2 – View 2: Recruitment and Participation](UseCaseDiagram/Padminton_PA2_UseCase-G%C3%B3c%20nh%C3%ACn%202%20-%20Tuy%E1%BB%83n%20ng%C6%B0%E1%BB%9Di%20v%C3%A0%20tham%20gia.jpg)

Figure 6.2 – View 2: Recruitment and Participation

## 6.2 Actors

| Actor | Description |
| --- | --- |
| Guest | A user who is not logged in (“Guest” in the C4 diagram in PA1 §3.1). Views courts, availability, and the recruitment board, and registers a player account. |
| Player | A user with a player account (“Player / Host” in the C4 diagram). Logs in/out, updates their own contact phone number and self-reported skill level, books and cancels their own courts, creates recruitment posts, and submits/tracks join requests. |
| Recruitment post host | A player who owns a particular post; edits it under BR-22 and reviews requests. They can confirm conversion of the post's hold into a booking through UC-15; not through F03, and with no facility-management permissions. |
| Administrator | A pre-provisioned administrator account: manages courts/hours/prices, views schedules, enters external bookings, and cancels external bookings under BR-06/BR-21. Cannot cancel player bookings or override other bookings/holds/soft locks. |

## 6.3 Use Case List

| ID | Use case | Primary actor | Priority | Related FRs |
| --- | --- | --- | --- | --- |
| UC-01 | Register Player Account | Guest | Must | FR-01–FR-02 |
| UC-02 | Log In | Player, Administrator | Must | FR-03, FR-05 |
| UC-03 | Log Out | Player, Administrator | Must | FR-04 |
| UC-04 | View Courts and Availability | Guest, Player | Must | FR-07–FR-09 |
| UC-05 | Direct Court Booking | Player | Must | FR-05, FR-10–FR-17 |
| UC-06 | Cancel Court Booking | Player (own booking); Administrator (external booking) | Must | FR-05, FR-18–FR-21, FR-29 |
| UC-07 | Manage Court Configuration | Administrator | Must | FR-05, FR-22–FR-26 |
| UC-08 | Create Recruitment Post with Court Hold | Player | Must | FR-05, FR-30–FR-34 |
| UC-09 | Find Recruiting Sessions | Guest, Player | Must | FR-36–FR-38 |
| UC-10 | Submit Join Request | Player | Must | FR-05, FR-39–FR-40, FR-45 |
| UC-11 | Review Join Requests | Recruitment post host | Must | FR-05, FR-41–FR-46 |
| UC-12 | View Facility Booking Schedule | Administrator | Must | FR-05, FR-27, FR-29, FR-53 |
| UC-13 | Update Player Profile | Player | Must | FR-05, FR-06 |
| UC-14 | Validate Court Interval | – (included use case) | Must | FR-12–FR-13, FR-15–FR-17, FR-28, FR-31, FR-48–FR-49 |
| UC-15 | Confirm Court Booking from Recruitment Post | Recruitment post host | Must | FR-05, FR-47–FR-49 |
| UC-16 | View In-App Notifications | Player | Could | FR-50–FR-52 |
| UC-17 | Enter External Booking | Administrator | Must | FR-05, FR-16–FR-17, FR-27–FR-29 |
| UC-18 | Edit Recruitment Post | Recruitment post host | Must | FR-05, FR-30, FR-32, FR-35, FR-46 |

# 7 Use Case Specifications

## 7.1 Use Case UC-01 – Register Player Account

| Use case ID | UC-01 |
| --- | --- |
| Use case name | Register Player Account |
| Brief description | A guest creates a player account and reports their skill level. |
| Primary actor | Guest |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-01–FR-02 |
| Trigger | The guest selects “Register”. |
| Pre-conditions | The guest is not logged in. |
| Post-conditions | Success: one new player account exists with a self-reported skill level and a contact phone number. |
| Main flow | 1. The system displays a form with display name, email, password, contact phone number and skill level, noting that skill is self-reported.<br>2. The guest enters information and selects a skill level.<br>3. The guest submits the form.<br>4. The system validates the fields under FR-01 and checks that the email is not registered.<br>5. The system creates an account with the player role, selected skill level, and supplied contact phone number.<br>6. The system reports successful registration and redirects to the login page. |
| Alternative flows | A1 (step 2): The guest leaves the page; the use case ends without saving data. |
| Exception flows | E1 (step 4): A field is invalid or the email is already in use; the system displays an error beside the corresponding field, retains entered data except the password, and returns to step 2.<br>E2 (step 5): A save error occurs; the system reports failure and creates no account. |
| Business rules | BR-01, BR-13 |
| Non-functional constraints | NFR-10: Password storage and authentication shall comply with the Supabase Auth requirements specified in NFR-10. NFR-05: Every input field shall have a label. |

## 7.2 Use Case UC-02 – Log In

| Use case ID | UC-02 |
| --- | --- |
| Use case name | Log In |
| Brief description | An account holder authenticates to use role-specific features. |
| Primary actor | Player, Administrator |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-03, FR-05 |
| Trigger | The user selects “Log In” or opens a page requiring login. |
| Pre-conditions | The account exists; the device has no session. |
| Post-conditions | Success: the device has an authenticated session identifying the account, and the user’s application role is determined from server-controlled profile data. Failure: no session is created. |
| Main flow | 1. The system displays email and password fields.<br>2. The user enters and submits credentials.<br>3. The system authenticates the credentials on the server.<br>4. The system establishes an authenticated session and retrieves the user’s application role from server-controlled profile data.<br>5. The system redirects players to the player page and administrators to the administration page. |
| Alternative flows | A1 (step 5): If the user came from a page requiring login and their role permits access, the system returns them to that page. |
| Exception flows | E1 (step 3): Credentials are incorrect; the system displays “Incorrect email or password” without identifying which field is wrong and returns to step 1.<br>E2 (step 4): Any role sent by the browser is ignored; only the role stored on the server is used. |
| Business rules | BR-01 |
| Non-functional constraints | Credentials are transmitted only over HTTPS. The server checks the token, role, and applicable ownership permissions on every protected API request, including direct calls (FR-05; NFR-11). Public endpoints remain accessible without authentication. |

## 7.3 Use Case UC-03 – Log Out

| Use case ID | UC-03 |
| --- | --- |
| Use case name | Log Out |
| Brief description | End the session on the current device. |
| Primary actor | Player, Administrator |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-04 |
| Trigger | The user selects “Log Out”. |
| Pre-conditions | The device has an authenticated session. |
| Post-conditions | The device no longer has a session; protected pages require login again. |
| Main flow | 1. The user selects Log Out.<br>2. The system removes the credentials (token) stored on the current device.<br>3. The system redirects to a public page. |
| Alternative flows | A1 (step 1): The session has already expired; the system redirects directly to a public page. |
| Exception flows | E1 (step 2): Network connectivity is lost; logout still completes because credentials are removed locally on the device. |
| Business rules | BR-01 |
| Non-functional constraints | NFR-11: After logout, protected API requests without valid authentication shall be rejected, and refreshing a protected page shall not expose protected data. |

## 7.4 Use Case UC-04 – View Courts and Availability

| Use case ID | UC-04 |
| --- | --- |
| Use case name | View Courts and Availability |
| Brief description | View court information, prices, and each time slot's status for a day. |
| Primary actor | Guest, Player |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-07–FR-09 |
| Trigger | The user opens Courts or Schedule. |
| Pre-conditions | The facility has courts and operating hours configured. Login is not required. |
| Post-conditions | Information is displayed; no data changes. |
| Main flow | 1. The system displays courts, address, operating hours, and prices.<br>2. The user selects a court and date.<br>3. The system reads web/external bookings, holds and soft locks valid under server time, and court configuration.<br>4. The system displays each slot's price and FR-09 label without exposing owners.<br>5. The user changes the date/court or selects an interval to start UC-05 if logged in. |
| Alternative flows | A1 (step 4): No available slots remain on the selected date; the system still displays the schedule and suggests another date or court.<br>A2 (step 5): A logged-in player selects a Held slot; the system explains why it cannot be booked (a recruitment hold or another booking in progress) without disclosing the owner, and the schedule stays open. |
| Exception flows | E1 (step 3): Data cannot be loaded; the system reports an error and allows retrying, without labeling slots of unknown status as Available. |
| Business rules | BR-02–BR-04, BR-08, BR-16, BR-20–BR-21 |
| Non-functional constraints | NFR-05: Court availability states shall be distinguishable using text or icons, not color alone. NFR-15: Public schedules shall not expose private contact details. |

## 7.5 Use Case UC-05 – Direct Court Booking

| Use case ID | UC-05 |
| --- | --- |
| Use case name | Direct Court Booking |
| Brief description | A player books a court interval starting from Available status; a soft lock protects the operation before being replaced with a booking. F03 does not convert recruitment holds. |
| Primary actor | Player |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-10–FR-17 |
| Trigger | The player selects an interval on the schedule and clicks “Book Court”. |
| Pre-conditions | The player is logged in. |
| Post-conditions | Success: exactly one Confirmed booking is created by replacing the operation's soft lock; no recruitment-post link is created. Failure: no partial booking is created and holds remain unchanged; soft locks are handled under BR-20. |
| Main flow | 1. The player selects a court, date, consecutive available slots, and Continue Booking.<br>2. The system calls UC-14; if the interval is valid and available, it atomically validates and issues a soft lock bound to the correct user/operation, expiring at min(creation time + S, start time), S = 15 minutes.<br>3. The player enters the headcount; the system calculates and displays a quote.<br>4. The player accepts the price and confirms before lock expiry.<br>5. The system calls UC-14 within the write operation, checking lock ownership/operation, validity, court configuration, headcount, and current price.<br>6. The system atomically replaces the soft lock with exactly one Confirmed booking.<br>7. The system displays the booking ID; the booking appears in My Bookings. |
| Alternative flows | A1 (steps 3–4): The player cancels the operation; release the soft lock without creating a booking.<br>A2 (step 5): The price has changed; display the new quote and return to step 3 if the lock is still valid, without extending it. |
| Exception flows | E1 (step 2 or 5): Invalid interval/headcount, expired lock, incorrect lock owner/operation, invalid court, or overlapping booking/hold/other soft lock; reject and refresh the schedule. A valid recruitment hold blocks F03 even if the caller owns it; do not issue a soft lock or automatically convert the hold.<br>E2 (step 7): The response is lost; the user checks My Bookings before retrying and does not assume the court remains available. |
| Business rules | BR-01, BR-03–BR-05, BR-15, BR-18, BR-20 |
| Non-functional constraints | NFR-08: Concurrent booking operations shall not produce overlapping court occupancies. NFR-11: Access to booking details shall be restricted by role and ownership. NFR-15: Private contact details shall be disclosed only through authorized operations. |

## 7.6 Use Case UC-06 – Cancel Court Booking

| Use case ID | UC-06 |
| --- | --- |
| Use case name | Cancel Court Booking |
| Brief description | A player cancels their own web booking, or an administrator cancels an external booking, under the same deadline C to release court occupancy. |
| Primary actor | Player (web booking owner); Administrator (external bookings only) |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-18–FR-21, FR-29 |
| Trigger | The player selects Cancel in My Bookings; the administrator selects Cancel External Booking from the administration schedule. |
| Pre-conditions | The principal is logged in and meets a role/booking-source combination allowed by BR-06. The booking is Confirmed; repeated requests for Canceled bookings follow A2. |
| Post-conditions | Successful cancellation: booking becomes Canceled, occupancy is released, and canceling user/time is recorded; any linked post becomes Court Canceled. The schedule displays current status under FR-09. Rejection: no cancellation changes occur; repeated submissions preserve the original cancellation history. |
| Main flow | 1. The principal opens the booking: the player from My Bookings; the administrator from the administration schedule, selecting an external-source booking.<br>2. The system displays details and cancellation deadline = start time − C, with C = 6 hours.<br>3. The principal confirms cancellation.<br>4. The server checks role, booking source/owner, status, and deadline under BR-06.<br>5. Atomically change the booking to Canceled, release occupancy, and record canceling user/time; retain creation history.<br>6. Display the result and update the schedule under FR-09; process no online payment/refund. |
| Alternative flows | A1 (step 3): The principal does not confirm; the booking remains unchanged.<br>A2 (step 4): After authorization checks, if the booking is already Canceled, return its stored status/history without reapplying the deadline or overwriting the first cancellation.<br>A3 (step 5): A web booking is linked to an F09 recruitment post; the post becomes Court Canceled/Closed and Pending requests become Invalid atomically (FR-21/FR-46). |
| Exception flows | E1 (step 4): The booking is Confirmed but deadline C has passed; reject and leave unchanged.<br>E2 (step 1 or 4): Incorrect role/source/owner; reject even direct API calls. Administrators cannot cancel player bookings; players cannot cancel external bookings.<br>E3 (step 5): Write failure; do not partially cancel or release the court before status/history is successfully saved. |
| Business rules | BR-01, BR-06, BR-19, BR-21 |
| Non-functional constraints | NFR-07: Cancellation deadlines shall be evaluated using server time, including the specified behavior for repeated authorized cancellation requests. NFR-11: Cancellation permissions shall be checked on the server. NFR-08: Concurrent cancellation requests shall record exactly one cancellation and preserve the original cancellation history. |

## 7.7 Use Case UC-07 – Manage Court Configuration

| Use case ID | UC-07 |
| --- | --- |
| Use case name | Manage Court Configuration |
| Brief description | An administrator adds/edits court information, switches Active/Suspended status for new bookings, and configures operating hours and prices while preserving existing bookings and holds. |
| Primary actor | Administrator |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-22–FR-26 |
| Trigger | The administrator opens Court Settings. |
| Pre-conditions | The administrator is logged in. |
| Post-conditions | Success: configuration/status is saved; new booking acceptance follows FR-25/BR-14 and existing bookings/holds remain valid. Rejection: the previous configuration remains unchanged. |
| Main flow | 1. The system displays courts, statuses, operating hours, and current prices.<br>2. The administrator adds a court or selects one to edit information, Active/Suspended status, operating hours, or prices.<br>3. The administrator saves.<br>4. The system validates that status is Active/Suspended, opening precedes closing by a multiple of 60 minutes, and each slot has exactly one price.<br>5. The system checks effects on future bookings and valid holds (BR-14).<br>6. The system saves changes and updates the published schedule and prices. |
| Alternative flows | A1 (step 2): The administrator selects Suspended and saves through steps 3–6. The system rejects soft-lock issuance, direct/external bookings, and new holds; Confirmed bookings and valid holds remain unchanged. F09 conversion still follows BR-14/BR-15.<br>A2 (step 2): The administrator selects Active and saves through steps 3–6. Only valid available intervals accept bookings; existing occupancy is not released and expired holds are not restored. |
| Exception flows | E1 (step 4): Invalid data; the system identifies erroneous fields and does not save.<br>E2 (step 5): The change would invalidate a booking or hold; the system rejects it and lists the affected court intervals.<br>E3 (any step): Users without administrator privileges are denied, including direct API calls. |
| Business rules | BR-01, BR-03, BR-05, BR-14, BR-20 |
| Non-functional constraints | NFR-11: Only authenticated administrators shall be allowed to access configuration-changing endpoints. Configuration saving is atomic; errors leave no partial configuration. |

## 7.8 Use Case UC-08 – Create Recruitment Post with Court Hold

| Use case ID | UC-08 |
| --- | --- |
| Use case name | Create Recruitment Post with Court Hold |
| Brief description | A player posts to find more people for a court interval and receives a time-limited court hold. |
| Primary actor | Player (becomes the host of the newly created post) |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-30–FR-34 |
| Trigger | The player selects “Create Recruitment Post”. |
| Pre-conditions | The player is logged in. |
| Post-conditions | Success: one Recruiting post and one valid hold belong to the player. Failure: no post or hold is saved. |
| Main flow | 1. The system displays court, date/time, title, optional description, skill range, h, a, and optional image fields.<br>2. The player enters and submits data.<br>3. The system checks the title and description lengths (FR-30), BR-10/13/17 and the L = 2 hold limit.<br>4. The system checks Hmin = 30 minutes and calls UC-14, including competing soft locks.<br>5. Create the post and hold atomically, with deadline = min(creation time + 48 hours, start time − 6 hours).<br>6. Display Held – court not yet booked, hold deadline, and available places. |
| Alternative flows | A1 (step 2): The player adds no image; the use case continues normally. |
| Exception flows | E1 (step 3): Invalid data or 2 valid holds already exist; reject without saving a post/hold.<br>E2 (step 4): Less than 6 hours 30 minutes remain before playing time, or another booking/hold/soft lock occupies the interval; reject and refresh the schedule. |
| Business rules | BR-01, BR-03–BR-04, BR-07, BR-09–BR-10, BR-13, BR-17, BR-20 |
| Non-functional constraints | NFR-07: Hold deadlines shall be evaluated using server time. Browser countdowns shall be used only for display. |

## 7.9 Use Case UC-09 – Find Recruiting Sessions

| Use case ID | UC-09 |
| --- | --- |
| Use case name | Find Recruiting Sessions |
| Brief description | Find posts still accepting participants using skill/date/time filters and sorting by playing time or skill. |
| Primary actor | Guest, Player |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-36–FR-38 |
| Trigger | The user opens the Recruitment Board. |
| Pre-conditions | Login is not required. |
| Post-conditions | Matching posts or a no-results state are displayed; no data changes. |
| Main flow | 1. The system loads posts accepting requests (BR-19).<br>2. The user selects skill, date, and start-time range filters.<br>3. The user selects Playing Time or Skill as the sort criterion, then ascending or descending order.<br>4. The system combines filters with AND and sorts by the selected criterion/direction. For Skill, use the lowest accepted level; ties use ascending start time (BR-13).<br>5. The user opens a post to view its title, description, images, host name, court, time, skill range, N, court status, recruitment status, hold deadline, and remaining places (BR-16). |
| Alternative flows | A1 (step 4): No results; the system displays “No matching sessions” and allows clearing filters. |
| Exception flows | E1 (step 5): The post has just become Full or Closed; the system displays its new status and hides Request to Join.<br>E2 (step 1): Data cannot be loaded; the system reports an error rather than displaying an empty result set. |
| Business rules | BR-08, BR-13, BR-16, BR-19 |
| Non-functional constraints | NFR-05: Filter and sort controls shall have labels and support keyboard operation. |

## 7.10 Use Case UC-10 – Submit Join Request

| Use case ID | UC-10 |
| --- | --- |
| Use case name | Submit Join Request |
| Brief description | A player requests to bring their group into a session. |
| Primary actor | Player (not the host of that post) |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-39–FR-40, FR-45 |
| Trigger | The player selects “Request to Join” on a post. |
| Pre-conditions | The player is logged in; the post is accepting requests. |
| Post-conditions | Success: one Pending request exists; remaining places are unchanged. After approval, the requester sees the host’s contact phone number until the playing start time (BR-16). Failure: no new request exists. |
| Main flow | 1. The system displays the skill range, remaining places, and group-size field (including the requester), and a notice that, if the request is approved, the host will see the requester’s profile contact phone number and the requester will see the host’s until the playing start time (BR-16).<br>2. The player enters the headcount and, optionally, the group skill range and a message to the host, and submits.<br>3. The system checks BR-11 and BR-13 against current data.<br>4. The system saves the request as Pending.<br>5. The system displays the request in My Requests. |
| Alternative flows | A1 (step 1): The player already has a Pending or Approved request for this post; the system displays that request instead of the form. |
| Exception flows | E1 (step 3): Invalid headcount, skill or group skill range outside the range, message longer than 200 characters, requester is the host, or requester was previously rejected on this post; the system rejects and explains the reason.<br>E2 (step 3): The post has just Closed or lacks sufficient places; the system rejects and displays current status. |
| Business rules | BR-01, BR-11, BR-13, BR-16, BR-19, BR-22 |
| Non-functional constraints | NFR-11: Applicants shall be able to view only their own requests. A recruitment post host shall be able to view requests for their own post. |

## 7.11 Use Case UC-11 – Review Join Requests

| Use case ID | UC-11 |
| --- | --- |
| Use case name | Review Join Requests |
| Brief description | The host approves or rejects requests within the available-place limit. |
| Primary actor | Recruitment post host |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-41–FR-46 |
| Trigger | The host opens the post's request list. |
| Pre-conditions | The host is logged in and owns the post. Viewing the request list does not require any Pending requests. Only a request that is still Pending may be approved or rejected. |
| Post-conditions | Approval: request becomes Approved and q increases exactly once; the host and the requester can then see each other’s contact phone number until the playing start time (BR-16). Valid rejection: Rejected, with q unchanged. Failed approval does not increase q; Invalid status under BR-19/BR-22 must still be reflected, without leaving invalid requests Pending. |
| Main flow | 1. Verify the host's ownership; evaluate post and request statuses using server time and all saved edits, then display the request list, q, r, and current post status.<br>2. The host selects a request still Pending and chooses Approve.<br>3. Recheck ownership, request status, whether the post is accepting requests, and k ≤ r in the same atomic operation.<br>4. If valid, record Approved, add k to q once, and synchronize linked-booking headcount under BR-18.<br>5. If r = 0, the post becomes Full and remaining Pending requests become Invalid.<br>6. Display the result; create no new booking. |
| Alternative flows | A1 (step 2): The host selects Reject; the system checks authorization and Pending status, then records Rejected; q remains unchanged.<br>A2 (after step 1): No Pending requests are available. The system displays existing requests with their current statuses, or an empty state if no requests exist. No approval or rejection is performed. |
| Exception flows | E1 (step 3): k &gt; r but the post is still Recruiting and the request remains valid; do not approve, and retain Pending status and q.<br>E2 (step 1 or 3): The request is still Pending but the post has just become Full/Closed, or an edit requires invalidating the request; change it to Invalid under BR-19/BR-22 without increasing q. If already Invalid, return that status; do not change Approved/Rejected requests.<br>E3 (step 3): Another operation has already Approved/Rejected the request; return current status without counting participants twice.<br>E4 (step 1 or 3): Caller is not the host; deny access without exposing the list. |
| Business rules | BR-01, BR-10, BR-12, BR-16, BR-18–BR-19, BR-22 |
| Non-functional constraints | NFR-08: Concurrent approvals shall not cause the approved headcount q to exceed the target a. |

## 7.12 Use Case UC-12 – View Facility Booking Schedule

| Use case ID | UC-12 |
| --- | --- |
| Use case name | View Facility Booking Schedule |
| Brief description | An administrator tracks web bookings, external bookings, holds, and soft locks in a centralized schedule. |
| Primary actor | Administrator |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-27, FR-29, FR-53 |
| Trigger | The administrator opens Booking Schedule. |
| Pre-conditions | The administrator is logged in. |
| Post-conditions | The list is displayed; no data changes. |
| Main flow | 1. Display the current date, grouped by court/time.<br>2. The administrator changes the date or filters by court.<br>3. The system displays bookings with their IDs, sources, customers or bookers, headcounts, total prices, and statuses. Valid recruitment holds and soft locks show their type, owner, and expiry (FR-27).<br>4. The administrator opens a booking’s details. For a web booking, the system displays the booking owner’s current contact phone number. For an external booking, the system displays the recorded customer contact information, entering administrator and creation time, and cancellation details when applicable, subject to FR-29 (FR-53).<br>5. Select Enter External Booking to start UC-17, or Cancel on an external booking to start UC-06; viewing the schedule does not automatically cancel bookings. |
| Alternative flows | A1 (step 3): No bookings, valid recruitment holds, or valid soft locks match the selected date and court filter. The system displays an empty state. If any matching records exist, they remain visible even when there are no bookings. |
| Exception flows | E1 (any step): Users without administrator privileges are denied. |
| Business rules | BR-01, BR-05–BR-06, BR-16, BR-20–BR-21 |
| Non-functional constraints | NFR-11: The administration schedule and its booking-detail endpoints shall be accessible only to authenticated administrators. NFR-15: Player contact details and external customer information shall be disclosed only through authorized operations (BR-16). |

## 7.13 Use Case UC-13 – Update Player Profile

| Use case ID | UC-13 |
| --- | --- |
| Use case name | Update Player Profile |
| Brief description | A player views and updates their own contact phone number and self-reported skill level. |
| Primary actor | Player |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-06 |
| Trigger | The player opens Profile and selects Edit Profile. |
| Pre-conditions | The player is logged in and accesses their own profile. |
| Post-conditions | Success: the valid profile changes are saved. A new skill level applies only to subsequently submitted requests; existing request skill snapshots remain unchanged. Failure: the previous profile values remain unchanged. |
| Main flow | 1. 1. The system displays the player's current contact phone number and skill level, together with the BR-13 skill scale and a self-reported label.<br>2. 2. The player changes the phone number, skill level, or both, and selects Save.<br>3. 3. The system verifies ownership, checks that the phone number is nonempty and the skill level belongs to the BR-13 scale, and saves the changes atomically.<br>4. 4. The system displays the updated profile. |
| Alternative flows | A1 (step 2): The player cancels editing or leaves all values unchanged; no profile data is changed. |
| Exception flows | E1 (step 3): The phone number is empty or the skill level is invalid. The system displays a field-specific error and retains the previously saved values.<br>E2 (step 3): A save error occurs. The system reports failure and retains the previously saved values. |
| Business rules | BR-01, BR-13, BR-16 |
| Non-functional constraints | Applicable system-wide NFRs remain in force, particularly NFR-11, NFR-15, and NFR-16. The interface shall identify skill levels as self-reported. |

## 7.14 Use Case UC-14 – Validate Court Interval

| Use case ID | UC-14 |
| --- | --- |
| Use case name | Validate Court Interval |
| Brief description | Validate occupancy rights and court-interval conditions in a shared flow for UC-05, UC-08, UC-15, and UC-17. |
| Primary actor | Same as the calling use case |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-12–FR-13, FR-15–FR-17, FR-28, FR-31, FR-48–FR-49 |
| Trigger | The calling use case requests validation before issuing or converting an occupancy right. |
| Pre-conditions | The calling use case authenticates the principal and specifies the court/time interval and operation type. UC-05/UC-17 only issue or confirm soft locks; UC-08 creates holds; only UC-15 requests hold conversion. The server checks permissions based on the calling use case and does not trust a client-declared operation type. |
| Post-conditions | Return Valid or Invalid with a reason appropriate to the operation; may validate a soft lock belonging to the caller. Only UC-15 may receive a result indicating a hold is eligible for conversion. No data is written by this use case itself. |
| Main flow | 1 The calling use case provides the court, requested time interval, and type of operation. 2 The system checks whether the requested interval is valid under BR-03 and BR-04, including any applicable exceptions under BR-14 and BR-15. 3 The system returns whether the interval is valid. If it is invalid, the system returns the reason. |
| Alternative flows | A1 (step 2): Intervals that only meet at a boundary do not conflict.<br>A2 (steps 2–3, UC-15 only): The host owns the correct valid hold, matching the court and entire interval; validate under BR-15, including a court suspended after the hold was created. This is not an exception for UC-05/UC-17.<br>A3 (step 2, soft-lock confirmation only): The valid lock matches the operation/caller; do not treat that lock itself as a conflict, but still check configuration and other rights. |
| Exception flows | E1 (steps 2–3): Incorrect authorization, expiry, invalid interval, partial overlap, or another right; return Invalid without overriding anything. UC-05 rejects recruitment holds, including the caller's own; administrators entering external bookings cannot convert player holds.<br>E2 (step 2): Hold conversion requested by any use case other than UC-15 is rejected; do not automatically route to F03. |
| Business rules | BR-01, BR-03–BR-04, BR-07–BR-08, BR-15, BR-20–BR-21 |
| Non-functional constraints | NFR-07: Time-dependent validation shall use server time. NFR-08: Validation performed as part of the calling operation shall preserve the requirement that court occupancies do not overlap under concurrent requests. |

## 7.15 Use Case UC-15 – Confirm Court Booking from Recruitment Post

| Use case ID | UC-15 |
| --- | --- |
| Use case name | Confirm Court Booking from Recruitment Post |
| Brief description | The host converts a post's hold into a booking directly from the recruitment-post page. |
| Primary actor | Recruitment post host |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-47–FR-49 |
| Trigger | The host selects “Confirm Court Booking” on their own post. |
| Pre-conditions | The host is logged in; the post has a valid hold. |
| Post-conditions | Success: a Confirmed booking is linked to the post, the hold is converted, and the post is Court Secured. Failure: no new booking exists and the hold deadline is unchanged. |
| Main flow | 1. The system loads the post, hold, and quote, prefilling p = h + q.<br>2. The host checks headcount under BR-18 and accepts the price.<br>3. Call UC-14 to recheck ownership, hold validity, exact interval, and absence of other rights; validate headcount and price.<br>4. Convert atomically under BR-15 without acquiring an additional soft lock.<br>5. Display the linked booking and Court Secured status. |
| Alternative flows | A1 (step 2): The host declines the price and exits; the hold deadline remains unchanged.<br>A2 (step 3): A previous submission has already converted the hold; the system returns the existing booking.<br>A3 (step 3): The price has changed; the system displays the new quote and returns to step 2 if the hold remains valid. |
| Exception flows | E1 (step 3): Incorrect host/hold, expired hold, wrong court or full time interval, overlapping occupancy right, or invalid headcount; reject without creating a booking. |
| Business rules | BR-01, BR-05, BR-07–BR-08, BR-15, BR-18, BR-20 |
| Non-functional constraints | NFR-07: Hold validity shall be evaluated using server time. NFR-11: The system shall verify the recruitment post host’s ownership before allowing conversion. |

## 7.16 Use Case UC-16 – View In-App Notifications (Could)

| Use case ID | UC-16 |
| --- | --- |
| Use case name | View In-App Notifications |
| Brief description | Users view notifications about request outcomes, booking confirmations, and approaching hold deadlines. |
| Primary actor | Player |
| Secondary actors | None |
| Priority | Could |
| Related requirements | FR-50–FR-52 |
| Trigger | The player opens Notifications. |
| Pre-conditions | F10 is implemented; the player is logged in. |
| Post-conditions | Opened notifications are marked as read; booking and request data remain unchanged. |
| Main flow | 1. The system loads only the user's notifications, newest first, distinguishing read from unread; for hosts, it uses server time to check valid holds that are within W of expiry and displays the corresponding warnings.<br>2. The user selects a notification.<br>3. The system displays details and marks it as read.<br>4. The user may open the related recruitment post or booking. |
| Alternative flows | A1 (step 1): No notifications exist; the system displays an empty list. |
| Exception flows | E1 (step 1 or 3): The notification does not belong to the user; the system denies access without exposing its content.<br>E2 (step 1): Loading fails; the system allows retrying. |
| Business rules | BR-16 |
| Non-functional constraints | NFR-07: Hold-expiry warnings shall be evaluated using server time when the host opens the application or Notifications (PA1 §3.2). |

## 7.17 Use Case UC-17 – Enter External Booking

| Use case ID | UC-17 |
| --- | --- |
| Use case name | Enter External Booking |
| Brief description | Record telephone, counter, or external-channel requests in the facility's shared booking schedule. |
| Primary actor | Administrator |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-16–FR-17, FR-27–FR-29 |
| Trigger | The administrator selects Enter External Booking from the administration schedule. |
| Pre-conditions | The administrator is logged in; the customer may have no player account. |
| Post-conditions | Success: one confirmed booking has source, customer, entering administrator, and server timestamp. Failure: no new booking exists and no other right is overridden. |
| Main flow | 1. The administrator selects a court/date/interval and continues.<br>2. The system calls UC-14 and issues a soft lock of at most 15 minutes for the administrator's operation.<br>3. The administrator enters customer name, optional contact, source channel, and headcount.<br>4. The system validates data and displays a quote.<br>5. The administrator accepts the price and confirms within the lock deadline.<br>6. The system calls UC-14, checks headcount, price, and lock, atomically replaces the lock with a booking, and saves FR-29 metadata.<br>7. Display the booking ID for the administrator to inform the customer; the public schedule shows Booked. |
| Alternative flows | A1 (steps 3–5): The administrator cancels before confirmation; release the soft lock without creating a booking.<br>A2 (step 6): The price changed; display the new price for renewed acceptance if the lock remains valid.<br>A3 (after step 7): The customer requests cancellation of a confirmed booking; end the entry flow and start UC-06 under BR-06, rather than using A1 to delete the created booking. |
| Exception flows | E1 (step 2 or 6): The interval is occupied, the lock expired, or data is invalid; reject without using administrator privileges to override anything.<br>E2 (any step): The caller is not an administrator; reject without exposing customer information. |
| Business rules | BR-01, BR-03–BR-06, BR-16, BR-18, BR-20–BR-21 |
| Non-functional constraints | NFR-07: Soft-lock validity shall be evaluated using server time. NFR-08: Concurrent external and web booking operations shall not produce overlapping court occupancies. NFR-15: External customer information shall be accessible only to administrators. |

## 7.18 Use Case UC-18 – Edit Recruitment Post

| Use case ID | UC-18 |
| --- | --- |
| Use case name | Edit Recruitment Post |
| Brief description | Edit recruitment information within limits that protect the court, time, hold deadline, and approved participants. |
| Primary actor | Recruitment post host |
| Secondary actors | None |
| Priority | Must |
| Related requirements | FR-05, FR-30, FR-32, FR-35, FR-46 |
| Trigger | The host selects Edit on their own post. |
| Pre-conditions | Logged in and owns the post; the post is Recruiting or Full, the court is under a valid hold or Court Secured, and playing time has not arrived. |
| Post-conditions | Success: information, N/r, status, and affected requests are updated atomically. Failure: all data remains as it was before editing. |
| Main flow | 1. The system checks permissions and displays the current title, description, skill range, h, a, and images; court, time, and hold deadline are read-only.<br>2. The host edits permitted fields and saves.<br>3. The system rechecks status, h/a/N, a ≥ q, skill, and images against current data.<br>4. The system saves atomically, retains Approved requests, invalidates Pending requests outside the new range, recalculates r/status, and updates booking headcount under BR-18.<br>5. Display the edited post; court, time, hold deadline, and agreed total remain unchanged. |
| Alternative flows | A1 (step 2): The host cancels editing; nothing is saved.<br>A2 (step 4): Increasing places makes r &gt; 0 on a Full post; change to Recruiting without restoring Invalid requests.<br>A3 (step 4): r = 0; change to Full and handle Pending requests under FR-46. |
| Exception flows | E1 (step 1 or 3): Not the host, hold expired, post Closed, or playing time reached; reject.<br>E2 (step 3): Invalid data, a &lt; q, or court/time/deadline edited; reject the entire change.<br>E3 (step 3): A newly approved request makes the data invalid; recheck and require loading current data. |
| Business rules | BR-01, BR-09–BR-10, BR-13, BR-17–BR-19, BR-22 |
| Non-functional constraints | NFR-11: The API shall verify that the caller owns the recruitment post before allowing edits. Saving and validation are atomic; ownership is protected at the API; errors leave no partially updated content or place counts. |
