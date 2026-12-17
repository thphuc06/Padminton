# Scenario data for local test sessions

`python -m app.cli.seed reset` loads every `*.sql` file in this folder, in name order, after the base configuration (PA4 Table 2.5d, "Scenario data"). It only runs against the local Supabase stack. Use it for data that system and acceptance test cases need *before* a session starts, exactly as stated in each test case's pre-conditions.

- Name files after the test cases, e.g. `tc-48_cancellation_roles.sql`.
- Write dates with the placeholders `{{D}}`, `{{D+1}}`, `{{D+2}}`, `{{D+3}}`; the reset replaces them with ISO dates. D is the session date + 7 days (TR4).
- Write times with an explicit offset, e.g. `tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)')`.
- Look up accounts and courts by e-mail and name, never by hard-coded IDs:
  `(select id from auth.users where email = 'playera@padminton.vn')`, `(select id from public.courts where name = 'Court 1')`.
- Respect the constraints of the schema, e.g. `created_at < expires_at <= start` for holds and soft locks.
- Most cases should instead create their data through the API or the UI during the run, with the test clock set first.

## Scenario folders for the system and acceptance runs

Each folder holds the pre-conditions of one or more test cases (PA4 Section 4) and is loaded **alone**, so cases that need the same court and time on date D do not disturb each other (TR4). Reset before every test case.

| Folder | Test cases | Data | Test clock |
|---|---|---|---|
| (none: omit `--scenarios`) | TC-43, TC-44, TC-45, TC-46, TC-74; TC-70, TC-71, TC-72, TC-84 (no clock needed); TC-77 (10:00 on D) | Base configuration only | 10:00 on D |
| `tc-40-41` | TC-40, TC-41 | Post P of Player A holding Court 2, 19:00-21:00 on D, deadline 13:00 | 10:30 on D |
| `tc-42` | TC-42 | Confirmed booking of Player B, Court 1, 18:00-19:00 on D | 10:30 on D |
| `f04-cancellation` | TC-47, TC-48, TC-75 | W1 (web, Player A, Court 1) and E1 (Telephone, Admin 1, customer "Le Minh Khoa"), 18:00-19:00 on D | 12:00:01, 11:59:59 or 12:00:00 on D |
| `tc-49` | TC-49 | Court Secured post of Player A, Court 3, 19:00-21:00 on D, 2 Approved and 1 Pending request | 10:30 on D |
| `tc-54` | TC-54, TC-57 | Post P of Player A, Court 2, 19:00-21:00 on D, [Average, Good], h = 4, a = 2, deadline 13:00; Player B Approved (q = 1), Player C Pending | 12:59:59 on D (TC-54), 10:30 on D (TC-57) |
| `tc-55` | TC-55 | Two valid holds of Player A: P on Court 2, 19:00-21:00 on D (deadline 13:00), Q on Court 3, 19:00-21:00 on D + 1 | 10:30 on D |
| `tc-88` | TC-88 | P with Players B and C Approved (q = a = 2, Full) and Player D's request Invalid | 10:30 on D |
| `f09-hold` | TC-56, TC-63, TC-64, TC-65, TC-66, TC-86 | P with Players B and C Approved (q = 2, p = h + q = 6, quote VND 300,000) | 10:30 or 11:00 on D (TC-64 run 1: 12:59, then 13:00) |
| `tc-73` | TC-73 | Court 1 on D: hold 14:00-15:00 (deadline 13:00, inserted directly, see the file), web booking 16:00-17:00, external booking 17:00-18:00; the run adds Player B's soft lock on 15:00-16:00 at 10:25 | 10:30 on D |
| `tc-85` | TC-85 | Confirmed booking of Player B, Court 1, 17:00-18:00 on D | 10:00 on D |
| (none) | TC-76, TC-87 | Base configuration only (TC-76 adds Court 5: local stack only) | 10:00 on D |
| `tc-50` | TC-50 | Court 1 on D + 1: Player B's bookings 18:00-19:00 and 21:00-22:00, Player A's hold 20:00-21:00 (deadline 14:00 on D + 1) | 10:00 on D |
| `tc-51` | TC-51 | 18:00-19:00 on D: booking on Court 1, hold on Court 2; the run adds Player B's soft lock on Court 3 | 10:30 on D |
| `f05-external` | TC-52, TC-53, TC-83 | W1 (web, Player A, Court 1) and E1 (Telephone, Admin 1, customer "Tran Van Nam", Court 3), 18:00-19:00 on D | 10:00 or 11:00 on D |
| `f08-post` | TC-79 | Post P of Player A, Court 2, 19:00-21:00 on D, [Average, Good], h = 4, a = 2, no request (used by every F08 folder below) | 10:00 on D |
| `tc-58` | TC-58 | P with Player B's Pending request; post P2 on Court 3 | 10:30 on D |
| `tc-59` | TC-59 | P with Player B Pending and Player C Rejected; P2 on Court 3, 16:00-18:00, hold expired at 10:00 (Closed) | 10:30 on D |
| `tc-60` | TC-60 | P with Player B Approved (q = 1) and Player C Pending for 2 | 10:30 on D |
| `tc-61` | TC-61 | P with Player B Approved (q = 1), Players C and D Pending for 1 | 10:30 on D |
| `tc-62` | TC-62 | P with Player B Pending | 11:00 on D, then 13:00, 18:59:59-19:00:01 |
| `tc-80` | TC-80, TC-81 | P with Pending requests of Player B (2), C (1) and D (1) | 11:00 on D |
| `tc-90` | TC-90 | P of Player A with Player B's Pending request; no notification | 11:00 on D |
| `tc-91` | TC-91 | Posts P (Court 2) and Q (Court 3) of Player A, both holds until 13:00 | 12:15 on D |
| `tc-82` | TC-82 | Two web bookings, one counter booking, one Canceled booking and one hold on D; the run adds Player D's soft lock | 10:00 on D |
| `uc-09` | TC-33, TC-34, TC-35, TC-78 | Recruitment board posts (see the file) | 10:00 on D |

## A test session on the local stack

From `src/backend`, with Docker Desktop and the Supabase stack running:

```bash
uv run --env-file ../../.env python -m app.cli.seed reset --sql ../../supabase/seed.sql \
  --scenarios ../../supabase/scenarios/<folder> --confirm-test-data      # prints D
uv run --env-file ../../.env python -m app.cli.seed accounts             # test accounts
(cd ../.. && APP_ENV=test docker compose up --build -d)                  # PowerShell: $env:APP_ENV="test"
uv run --env-file ../../.env python ../../scripts/tc_api.py clock <D>T10:00:00
```

Then run the web client (`cd src/frontend && npm run dev`) and follow the test case steps. Use a second browser window in private mode, or open `http://127.0.0.1:5173` next to `http://localhost:5173`, for a second account. For the steps that call the API directly, use `scripts/tc_api.py` (`--as playerb PUT /booking-attempts/new '{...}'`). Record the actual result, status and environment (local, commit SHA, browser and version, viewport width) in `docs/test/test-report.md`.
