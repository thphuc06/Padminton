# Scenario data for local test sessions

`python -m app.cli.seed reset` loads every `*.sql` file in this folder, in name order, after the base configuration (PA4 Table 2.5d, "Scenario data"). It only runs against the local Supabase stack. Use it for data that system and acceptance test cases need *before* a session starts, exactly as stated in each test case's pre-conditions.

- Name files after the test cases, e.g. `tc-48_cancellation_roles.sql`.
- Write dates with the placeholders `{{D}}`, `{{D+1}}`, `{{D+2}}`, `{{D+3}}`; the reset replaces them with ISO dates. D is the session date + 7 days (TR4).
- Write times with an explicit offset, e.g. `tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)')`.
- Look up accounts and courts by e-mail and name, never by hard-coded IDs:
  `(select id from auth.users where email = 'playera@padminton.vn')`, `(select id from public.courts where name = 'Court 1')`.
- Respect the constraints of the schema, e.g. `created_at < expires_at <= start` for holds and soft locks.
- Most cases should instead create their data through the API or the UI during the run, with the test clock set first.
