-- PA4 TC-42 (F03, AC-11a, AC-11b, AC-11d): a Confirmed web booking by Player B on Court 1,
-- 18:00-19:00 on date D, for run 3 (overlap). Runs 1 and 2 (past start, outside the
-- operating hours) need only the base configuration. Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-42 --confirm-test-data
--
-- Then set the test clock to 10:30 on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playerb@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4, 150000, timestamptz '{{D}} 09:00+07' from claim;
