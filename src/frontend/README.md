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
| `src/api/` | `client.ts` (fetch wrapper, `ApiError`), one module per API area (`accounts.ts`, `courts.ts`), `useApiData.ts` (load / reload / abort), `useApiHealth.ts` |
| `src/auth/` | `AuthProvider` (Supabase session + profile from `GET /me`), `useAuth()`, `RequireAuth` |
| `src/components/` | Layout (header, P-05 account menu, server status), form fields, icons, `Dialog` (native `<dialog>`), `DateField`, `SlotGrid`, price and opening-hours cards |
| `src/pages/` | One component per screen; `PlaceholderPage` for screens of features not merged yet |
| `src/lib/` | Vietnamese messages, BR-13 skill scale, client-side validation, formatting (VND, venue dates and times), price list (`venue.ts`), slot labels and selection (`slots.ts`) |

## Screens of F02 (UC-04)

| Path | Screen | Notes |
|---|---|---|
| `/?date=&part=&free=1` | G-01 Court list | Address, opening hours, price list, free slots per court for the chosen day and part of the day |
| `/courts/:courtId?date=&from=&to=` | G-02 Court details | One FR-09 label per slot; a Held slot opens a modal that explains why it cannot be booked (UC-04 A2); a guest who books gets the G-03 sign-in modal and comes back to the same slots after log-in |

Filters and the chosen slots live in the URL, so a reload, a shared link and the trip through log-in keep them. The schedule is reloaded every minute while the tab is visible, because holds and soft locks expire by server time (FR-08).

### Hand-over from G-02 to P-03 (F03) and M-03 (F06)

A player who chose consecutive Available slots continues with `bookingUrl(interval)` (“Đặt sân ngay”, P-03 at `/bookings/new`) or `newMatchUrl(interval)` (“Tạo kèo”, M-03 at `/matches/new`), both in `src/routes.ts`. The query is `?court_id=<id>&start=<ISO>&end=<ISO>`, with the instants exactly as `GET /schedule` returned them (`+07:00`). The target page reads it with `readInterval(searchParams)` and sends it to its API, which validates the interval again (UC-14); the URL is never trusted. Both routes are placeholders until F03 and F06 replace them.

## Conventions

- **UI text is Vietnamese** (team decision). The API returns stable error codes; map them to text in `src/lib/messages.ts`. JSON fields are snake_case, as in the API.
- **Log in and log out** go through Supabase Auth (`useAuth().signIn / signOut`). Every business request goes to the API with `apiRequest(path, { token: await getToken() })`; the browser never reads tables (ADR-002, DG-03).
- **Roles** come from `GET /me`, never from the token. Wrap a screen in `<RequireAuth role="player">` or `role="admin"`; the server checks every request again (FR-05).
- **Accessibility (NFR-05)**: use `TextField` / `SelectField` (visible label, hint, error linked with `aria-describedby`), show states with text or an icon as well as colour, and keep every control usable with the keyboard. Pages must work from 360 px without horizontal scrolling (NFR-12).
- **Skill levels** are always labelled self-reported (`SELF_REPORTED_NOTE`, NFR-16).
- **Times** are shown in Asia/Ho_Chi_Minh (`src/lib/format.ts`); the server clock decides every deadline (NFR-07).
- **Styles**: design tokens (colours, radius, shadow) are CSS variables at the top of `src/index.css`; the Be Vietnam Pro font is self-hosted through `@fontsource/be-vietnam-pro` (no third-party font request).

## Replacing a placeholder screen

Each feature replaces its `PlaceholderPage` route in `src/App.tsx` with its page component, keeping the path from `src/routes.ts`. Add its API calls to a new module in `src/api/` and its messages to `src/lib/messages.ts`.
