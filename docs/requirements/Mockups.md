# 8 Prototype / Mockups

The mockups for PA2 are kept in Figma. This file only links to them; Figma is the source of truth. Screens are designed for desktop web (1440 px), with 360 px mobile versions of G-02, P-03, M-01 and M-02.

## Figma file

- File: [Padminton – Mockups](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1)
- Pages: [00 Foundations](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=0-1) · [01 Components](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=1-2) · [02 Guest & Player](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=1-3) · [03 Admin](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=1-4)
- Supporting frames: [Style guide](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=4-2) · [User flow](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=32-1120) · [Accessibility notes](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=16-2)

## Interactive prototype

| Flow | Starts at | Link |
| --- | --- | --- |
| A · Guest → sign in → book | G-01 Court list | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=9-2&starting-point-node-id=9-2) |
| B · Book directly or create a match | G-02 Court details (signed in) | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=26-605&starting-point-node-id=26-605) |
| C · Join a match with your group | M-01 Match board | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=28-762&starting-point-node-id=28-762) |
| C · Host – review requests, confirm court | M-04 Host – manage match | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=29-1066&starting-point-node-id=29-1066) |
| D · Log out (UC-03) | P-02 Profile | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=19-77&starting-point-node-id=19-77) |
| E · Mobile 360 – book a court | G-02 Court details (mobile) | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=167-1310&starting-point-node-id=167-1310) |
| Admin | A-01 Court management | [Open](https://www.figma.com/proto/r8t4DO1pfiCIxpL14KoAE1?node-id=30-328&starting-point-node-id=30-328) |

## Screens

Use case names follow the Use Case List in the SRS (PA2 §6.3).

| Screen | Related use case(s) | Mockup / link |
| --- | --- | --- |
| G-01 Court list | UC-04 View Courts and Availability | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=9-2) |
| G-02 Court details (guest / signed in) | UC-04 View Courts and Availability; UC-05 Direct court booking; UC-08 Create Recruitment Post with Court Hold | [Guest](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=26-356) · [Signed in](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=26-605) |
| G-03 Sign-in required (modal) | UC-02 Log In; UC-01 Register Player Account | [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=10-702) |
| P-01 Sign up / Log in | UC-01 Register Player Account; UC-02 Log In | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=19-2) |
| P-02 Profile | UC-13 Update Self-Reported Skill | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=19-77) |
| P-03 Confirm booking | UC-05 Direct court booking (one or more consecutive slots) | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=27-676) |
| M-03 Create a match (modal) | UC-08 Create Recruitment Post with Court Hold | [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=27-769) |
| P-04 My bookings + Cancel booking modal | UC-05 Direct court booking (My bookings list, FR-14); UC-06 Cancel Court Booking | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=20-156) · [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=20-273) |
| P-05 Account menu – Log out (player / admin) | UC-03 Log Out | [Player](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=153-1207) · [Admin](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=153-1763) |
| M-01 Match board | UC-09 Find Recruiting Sessions | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=28-762) |
| M-02 Match details | UC-09 Find Recruiting Sessions (match details); UC-10 Submit Join Request | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=28-1058) · [Group of 1 (state)](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=122-1199) |
| M-04 Host – manage match + Confirm court and Edit match modals | UC-11 Review Join Requests; UC-15 Confirm Court Booking from Recruitment Post (Should); UC-18 Edit Recruitment Post | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=29-1066) · [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=23-960) · [Edit match](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=117-1136) |
| M-05 My matches | UC-10 Submit Join Request (My requests, FR-40) | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=23-989) |
| Mobile 360 px – G-02, P-03, M-01, M-02 | UC-04; UC-05; UC-08; UC-09; UC-10 | [G-02](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=167-1310) · [P-03](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=167-1570) · [M-01](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=167-1695) · [M-02](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=167-1983) |
| A-01 Court management + Suspend court modal | UC-07 Manage Court Configuration | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=30-328) · [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=11-201) |
| A-02 Add / Edit court | UC-07 Manage Court Configuration | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=30-487) |
| A-03 Operating hours | UC-07 Manage Court Configuration (operating hours) | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=13-164) |
| A-04 Price rules + Add price rule modal | UC-07 Manage Court Configuration (price rules) | [Screen](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=30-562) · [Modal](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=30-677) |
| A-05 Schedule + Add booking and Booking details modals | UC-12 View Facility Booking Schedule; UC-17 Enter External Booking; UC-06 Cancel Court Booking (external bookings only) | [Schedule](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=57-286) · [Add booking](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=60-348) · [Booking details](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=60-438) |

## Accessibility

Checked against WCAG 2.2 AA: text contrast of at least 4.5:1, a visible label on every input, text labels on icon-only controls, slot and booking states shown with an icon and text (never colour alone), and a visible focus state on every button and field. Keyboard tab order is recorded in the [Accessibility notes](https://www.figma.com/design/r8t4DO1pfiCIxpL14KoAE1?node-id=16-2) frame.
