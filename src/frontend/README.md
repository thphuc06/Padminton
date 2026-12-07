# Padminton web client

React + TypeScript single-page application (PA3 Section 3). See the repository README for local setup.

```bash
npm ci
npm run dev        # http://localhost:5173 (API on :8000, Supabase local stack running)
npm run lint
npm run typecheck
npm run build
npm run e2e        # Playwright, see e2e/README.md
```

## Code layout

| Path | Content |
|---|---|
| `src/main.tsx`, `src/App.tsx` | Router and the screens of PA3 Section 6.1 (`src/routes.ts` holds the paths) |
| `src/api/` | `client.ts` (fetch wrapper, `ApiError`; JSON or `FormData` bodies), one module per API area (`accounts.ts`, `courts.ts`, `bookings.ts`, `facility.ts`, `posts.ts`, `joinRequests.ts`, `notifications.ts`), `useApiData.ts` (load / reload / abort), `useApiHealth.ts` |
| `src/auth/` | `AuthProvider` (Supabase session + profile from `GET /me`), `useAuth()`, `RequireAuth` |
| `src/components/` | Layout (header, P-05 account menu, server status), form fields, icons, `Dialog` (native `<dialog>`), `DateField` and `DateInput` (a native date input shown as dd/mm/yyyy whatever the browser's locale), `NotificationBell` (header link with the unread count), `SlotGrid`, price and opening-hours cards, F04 `BookingCancellationDialog`, F05 `ExternalBookingDialog`, F06 `PostFields`, `ImagePicker`, `PostStatus`, F07 `BoardCard`, `PlacesMeter`, `JoinPanel`, F08 `HostJoinRequests`, F09 `MatchCourtCard`, F10 `HoldExpiryWarnings` |
| `src/pages/` | One component per screen (the administrator screens A-01 to A-04 share `AdminSettingsPages.tsx`) |
| `src/lib/` | Vietnamese messages, BR-13 skill scale, client-side validation, formatting (VND, venue dates and times), price list (`venue.ts`), slot labels and selection (`slots.ts`), the policy parameters used in wording (`policy.ts`, PA2 Table 5.3a), post statuses and image URLs (`posts.ts`), board filters and their URL form (`board.ts`), `useAutoRefresh`, `useFieldFocus` |

## Screens of F02 (UC-04)

| Path | Screen | Notes |
|---|---|---|
| `/?date=&part=&free=1` | G-01 Court list | Address, opening hours, price list, free slots per court for the chosen day and part of the day |
| `/courts/:courtId?date=&from=&to=` | G-02 Court details | One FR-09 label per slot; a Held slot opens a modal that explains why it cannot be booked (UC-04 A2); a guest who books gets the G-03 sign-in modal and comes back to the same slots after log-in |

Filters and the chosen slots live in the URL, so a reload, a shared link and the trip through log-in keep them. The schedule is reloaded every minute while the tab is visible, because holds and soft locks expire by server time (FR-08).

### Hand-over from G-02 to P-03 (F03) and M-03 (F06)

A player who chose consecutive Available slots continues with `bookingUrl(interval)` (“Đặt sân ngay”, P-03 at `/bookings/new`) or `newMatchUrl(interval)` (“Tạo kèo”, M-03 at `/matches/new`), both in `src/routes.ts`. The query is `?court_id=<id>&start=<ISO>&end=<ISO>`, with the instants exactly as `GET /schedule` returned them (`+07:00`). The target page reads it with `readInterval(searchParams)` and sends it to its API, which validates the interval again (UC-14); the URL is never trusted. P-03 is described in the F03/F04 section, M-03 in the F06 section.

## Screens of F06 (UC-08, UC-18)

| Path | Screen | Notes |
|---|---|---|
| `/matches/new?court_id=&start=&end=` | M-03 Create a match | Shows the interval, the price and the hold deadline the server would give now (`GET /holds/preview`) and the player's valid holds out of L. An interval that cannot be held (past, too close to play, taken meanwhile) replaces the form with the reason and a link back to the same day on G-02. Creating sends `FormData` (`POST /posts`) and opens M-04 |
| `/my-matches/:postId` | M-04 Host – manage match | Host only (another player gets the 403 page). Court and recruitment status, hold deadline, N, q, r, description and images (FR-32), and the Edit match modal (UC-18): only changed fields are sent, the court, time and hold deadline are read-only; the modal cannot be closed while an edit is sent, and after a stale edit the fields the host did not change show the reloaded values. The "Sân" card confirms the held court as a booking (F09, UC-15). Reloaded every minute, so the post closes at its deadline by server time |
| `/my-matches?tab=hosted\|requests` | M-05 My matches | "Kèo tôi làm chủ" lists `GET /me/posts`, latest session first |

Every field is checked in the browser with the server's rules (`postFieldCodes`, `addImages` in `src/lib/validation.ts`), so nothing invalid is sent; the server checks again and its field codes are shown the same way. `multipart/form-data` sends every line break as CR LF; the server stores it as LF and counts it as one character, and so does the browser (`normalizeLineBreaks`, `descriptionLength`). h + a is at most 32,767 in total (`headcountTotalCode`, `total_out_of_range` on `additional_places`), as on the server. Images are JPG or PNG up to 5 MB, three per post; the API returns object paths and `imageUrl()` builds the public URL from `VITE_SUPABASE_URL`. Never send these requests as JSON: the API answers `422 body: form_data_required`.

**F08 and F09 on M-04.** Below 900 px the "Sân" card comes first, then the requests and the details. The main column lists the join requests (F08: approve or reject, the requester's phone after approval). The side column starts with the "Sân" card (`MatchCourtCard`, F09, UC-15): while the hold is valid it shows the time left by server time (`GET /posts/{id}/booking-quote`), the quote and "Xác nhận đặt sân", which opens the Confirm court modal with the headcount prefilled as h + q (at least h + q, BR-18). A changed price shows the new total for renewed acceptance (AC-48); an expired hold reloads the post (Hold Expired, AC-47). After the conversion the page shows the booking code and reloads the post (Court Secured). After an approval, a conversion or an edit, the page calls `reload()` so q, r and the statuses come from the server again.

## Screens of F07 (UC-09)

| Path | Screen | Notes |
|---|---|---|
| `/matches?date=&start_from=&start_to=&skill=&sort=&order=` | M-01 Match board | Public. Lists what `GET /posts` returns: only posts accepting requests (BR-19). The query uses the API's parameter names and omits the defaults, so a filtered board can be reloaded or shared. No match shows "Không có kèo phù hợp" with "Xóa bộ lọc"; a load failure shows an error, never an empty board. Shows 12 posts, then 12 more per "Xem thêm" (the API returns the whole board); on phones the filters fold behind "Bộ lọc và sắp xếp" |
| `/matches/:postId` | M-02 Match details | Public fields only (BR-16). The side card (`JoinPanel`) offers "Quản lý kèo" to the host and nothing once the post is Full or Closed (UC-09 E1). Reloaded every minute |

**F08 on M-02 and M-05.** `JoinPanel` shows the join-request form of UC-10 on a recruiting post that is not the reader's own (a guest is asked to log in first), or the reader's request and its status once sent. "Yêu cầu đã gửi" on M-05 lists `GET /me/join-requests`; the host's phone is shown only after approval.

## Screens of F03 and F04 (UC-05, UC-06)

| Path | Screen | Notes |
|---|---|---|
| `/bookings/new?court_id=&start=&end=` | P-03 Confirm booking | Player only. Opening it starts the attempt (`PUT /booking-attempts/{operation_id}`, a soft lock of S = 15 minutes shown as a countdown by server time); "Quay lại" releases it. A changed price shows the new total to accept again; a taken interval opens "Không đặt được sân" with the reason |
| `/my-bookings?booking=` | P-04 My bookings | Player only. "Sắp tới" and "Đã qua & đã hủy"; "Hủy" opens the cancellation modal, which rechecks the deadline (C = 6 hours) with the server. `?booking=<id>` (from a notification) opens the right tab and focuses that row |

## Screens of F05 (UC-07, UC-12, UC-17)

| Path | Screen | Notes |
|---|---|---|
| `/admin` | A-01 Court management | Administrator only, like every `/admin` page. Courts with status, price range and number of upcoming bookings; "Thêm sân" and "Sửa" open the A-02 court modal, "Tạm ngưng" / "Mở lại" change the status |
| `/admin/hours` | A-03 Opening hours | One opening and closing time for every court; refused when a booking or hold would fall outside |
| `/admin/prices` | A-04 Price rules | The base price and the peak rules, edited in a modal |
| `/admin/schedule?date=&court_id=` | A-05 Schedule | A court × hour grid on wide screens and a list on phones; "Thêm lịch đặt" enters a telephone, counter or other booking (UC-17) through its own soft lock; external bookings can be canceled here, player bookings cannot (BR-06) |

## Notifications (F10, UC-16)

| Path | Screen | Notes |
|---|---|---|
| `/notifications` | Notifications | Player only, through the header bell (with the unread count) or the account menu. The caller's request decisions and booking confirmations, newest first, unread ones highlighted; opening one marks it read and links to the match or to P-04 |

`HoldExpiryWarnings` (in `Layout`) shows "Sân giữ sắp hết hạn" on every page to a host whose hold expires within W = 30 minutes, by server time (FR-51).

## Conventions

- **UI text is Vietnamese** (team decision). The API returns stable error codes; map them to text in `src/lib/messages.ts`. JSON fields are snake_case, as in the API.
- **Log in and log out** go through Supabase Auth (`useAuth().signIn / signOut`). Every business request goes to the API with `apiRequest(path, { token: await getToken() })`; the browser never reads tables (ADR-002, DG-03).
- **Roles** come from `GET /me`, never from the token. Wrap a screen in `<RequireAuth role="player">` or `role="admin"`; the server checks every request again (FR-05).
- **Accessibility (NFR-05)**: use `TextField` / `SelectField` (visible label, hint, error linked with `aria-describedby`), show states with text or an icon as well as colour, and keep every control usable with the keyboard. Pages must work from 360 px without horizontal scrolling (NFR-12).
- **Skill levels** are always labelled self-reported (`SELF_REPORTED_NOTE`, NFR-16).
- **Times** are shown in Asia/Ho_Chi_Minh (`src/lib/format.ts`); the server clock decides every deadline (NFR-07).
- **Styles**: design tokens (colours, radius, shadow) are CSS variables at the top of `src/index.css`; the Be Vietnam Pro font is self-hosted through `@fontsource/be-vietnam-pro` (no third-party font request).

## Adding a screen

Add its path to `src/routes.ts` and its route to `src/App.tsx` (inside `RequireAuth` when it needs a role), its API calls to a module in `src/api/` and its messages to `src/lib/messages.ts`.
