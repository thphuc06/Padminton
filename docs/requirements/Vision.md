# 2 Vision
## 2.1 Preliminary Problem Statement
Padminton is a responsive web application for booking badminton courts and organising games at one venue with multiple courts under common management. For this academic project, the team assumes the role of venue owner and operator. The proposed system addresses the coordination needed when players recruit participants through separate messages while arranging a court through another process. A public discussion about joining badminton sessions in Ho Chi Minh City and a court-rental case study in Indonesia illustrate related information and booking needs [[1]](https://www.reddit.com/r/badminton/comments/1cguhvq), [[2]](https://doi.org/10.51601/ijse.v6i1.319). The team's local requirements will be refined in PA2.

Visitors can view court information, operating hours, prices, available playing intervals and public game posts. They must register and log in before booking a court, creating a post or requesting to join a game. Registered players maintain a self-reported skill level to help them find posts with a suitable accepted range. A player who creates a game post acts as its host and manages the associated participation requests.

A player who already has a group can select a court and an available interval, enter the group's participant count and review the calculated court price. The system validates the request against operating hours, participant-count rules, confirmed bookings and active holds. A valid direct booking is confirmed automatically, and the player can view its court, time and booking status. The booking owner can cancel under the venue's cancellation policy. An accepted cancellation releases the interval and updates any linked game information.

A player who needs additional participants can create a game post with a selected court and interval, an accepted skill range, the number of places to recruit and an optional photo. If the interval is still available, the system creates a temporary hold and displays its expiry time. The post shows whether its court is temporarily held or confirmed. Confirmed bookings and active holds must prevent overlapping allocation of the same court, including when requests arrive at the same time.

Players can browse open game posts, filter by playing time and skill level, and sort results by playing time. Before applying, a player can review the venue, time, accepted skill range, remaining places and court status. A join request states how many people the applicant represents. The host approves or rejects the request; approval updates the remaining places without exceeding capacity. Applicants can view their request outcomes in the application. Approval allocates places in the game and does not itself confirm the court booking.

F09, prioritised as Should-have, is planned to let the host convert a valid hold into a confirmed booking after reviewing the court price. The system rechecks hold validity and court availability before confirmation, then links the booking to the post. An expired hold cannot be confirmed and must stop blocking the interval. The post must show that its court reservation has expired so that an earlier join approval is not mistaken for a secured court. Rules for closing or reopening the post and handling existing join approvals after expiry will be specified in PA2.

An administrator maintains court information, operating hours, pricing rules and reservation schedules for both booking paths. In-app notifications are a Could-have feature for request outcomes, approaching hold expiry and booking confirmation; the main screens must display these states even if notifications are deferred. Payments are settled outside Padminton. Hold duration, extension rules, cancellation cutoffs and participant-count limits will be specified in PA2. Existing services provide related booking or session-management functions [[3]](https://tuyenvanglai.com/),[[4]](https://courtex.app/solutions/rsvp-waitlists/),[[5]](https://wiki.alobo.vn/article/alobo-2103-cap-nhat-phien-ban-alobo-quan-ly-alobo-dat-lich/); Padminton focuses on connecting recruitment with court reservation within the managed venue.

The application runs in modern desktop and mobile browsers supporting HTML5 and JavaScript and requires an internet connection. A server-side REST API over HTTPS enforces permissions and reservation rules, while a relational database stores the business records. Court times use Asia/Ho_Chi_Minh, and the server determines hold validity. PA0 proposes React with TypeScript, FastAPI, PostgreSQL on Supabase and Supabase Storage for photos. PA1 Section 3 records the technical design and deployment decisions. Project documentation follows the English course template and includes editable diagram sources.

## 2.2 Product Position Statement
| Element | Content |
| --- | --- |
| For | Badminton players and the operator of a single managed venue. |
| Who | Need to coordinate court availability and player participation with clear times, skill ranges, capacity and outcomes. |
| The (product name) | Padminton is a web application for court booking and player-organised badminton games. |
| That | Links direct booking, temporary holds, host-approved participation and court confirmation in one workflow. |
| Unlike | Recruiting participants through separate chat messages while arranging the court through an independent process. |
| Our product | Maintains a connection between each game post, participant list, hold expiry and final booking status within the managed venue. |

## 2.3 Stakeholders and Users
| # | Stakeholder / user | Description | Main interests |
| --- | --- | --- | --- |
| 1 | Venue owner and operator | The team assumes this business role for the academic MVP. | Reliable allocation, clear prices and workable operating policies. |
| 2 | Registered player | Books a court or requests to join a game, possibly representing a group. | Suitable time and skill range, visible capacity and clear request outcomes. |
| 3 | Host | A player organising and owning a particular game post. | Review requests, control headcounts, monitor hold expiry and confirm the court. |
| 4 | Administrator | An authorised account managing courts, operating hours, prices and schedules. | Consistent records, controlled edits and protection of existing reservations. |
| 5 | Visitor | An unauthenticated person viewing public information. | Explore the venue, prices, availability and open games before registering. |

The host is a registered player acting on their own game post. The venue owner and operator define business policies; the administrator performs the authorised management tasks.

## 2.4 Scope and Key Features
| ID | Feature | Description | Priority (M/S/C/W) |
| --- | --- | --- | --- |
| F01 | Account and access control | Users register, log in and set a self-reported skill level. Access depends on the role (guest, player, admin); guests can only browse. | Must |
| F02 | Court information and availability | Anyone can view courts, prices, opening hours and free time slots without an account. A slot is free only if it has no confirmed booking and no active hold. | Must |
| F03 | Direct court booking | A player books a free slot, enters the number of players and sees the calculated price. Valid bookings are confirmed automatically. | Must |
| F04 | Booking cancellation | A player cancels a booking under the cancellation policy, and the slot becomes available again. | Must |
| F05 | Court and price management | The admin adds, edits or suspends courts and sets opening hours and price rules (e.g., peak-hour prices). | Must |
| F06 | Match post with temporary hold | A host publishes a post with a court, a time slot, an accepted skill range, the number of players needed and an optional photo. The slot is held for a limited time. | Must |
| F07 | Match board filtering | Players browse open match posts and filter and sort them by skill level and playing time. | Must |
| F08 | Join requests and host approval | Players request to join and state how many people they bring. The host approves or rejects each request, and the system tracks the remaining spots. | Must |
| F09 | Booking from a match post | The host turns the temporary hold into a confirmed booking for the group. The system checks again that the hold is still valid and no conflicting reservation exists. | Should |
| F10 | In-app notifications | Users are notified when a join request is approved or rejected, a hold is about to expire, or a booking is confirmed. | Could |

Out of scope:
- Online payment, bookings are paid at the venue
- Real-time chat between players
- Automatic matchmaking
- Verification of skill levels (they remain self-reported)
- Onboarding other court owners or venues onto the platform
- E-mail and browser/mobile push notifications
- Player ratings and reviews
- Advanced business analytics and reports
- Native mobile apps (the product is a responsive web app)

## References
The following web sources were checked for the original draft on 16 October 2026.

**[1]** “Any badminton drop in places in Vietnam?” Reddit, r/badminton, Apr. 30, 2024. Accessed: Oct. 16, 2026. [Online]. Available: <https://www.reddit.com/r/badminton/comments/1cguhvq>

**[2]** M. R. Adinoval, R. M. Maharani, and A. Jazuli, “Development of a Web Based Badminton Court Rental Information System with the Laravel Framework,” International Journal of Science and Environment, vol. 6, no. 1, pp. 200–206, 2026, doi: [10.51601/ijse.v6i1.319](https://doi.org/10.51601/ijse.v6i1.319).

**[3]** Tuyển Vãng Lai, “Giao lưu cầu lông — tìm người đánh và ghép sân theo tỉnh thành.” Accessed: Oct. 16, 2026. [Online]. Available: <https://tuyenvanglai.com/>

**[4]** Courtex, “RSVP and waitlist management for badminton.” Accessed: Oct. 16, 2026. [Online]. Available: <https://courtex.app/solutions/rsvp-waitlists/>

**[5]** ALOBO Wiki, “[ALOBO 2.10.3] – Cập nhật phiên bản ALOBO Quản lý + ALOBO Đặt lịch,” Sep. 21, 2026. Accessed: Oct. 16, 2026. [Online]. Available: <https://wiki.alobo.vn/article/alobo-2103-cap-nhat-phien-ban-alobo-quan-ly-alobo-dat-lich/>
