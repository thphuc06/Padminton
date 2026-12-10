-- PA4 TC-85 (F03, UC-14 A1, BR-03, BR-04): a Confirmed web booking by Player B on Court 1,
-- 17:00-18:00 on date D. 18:00-19:00 (peak, VND 150,000) has no occupancy right.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-85 --confirm-test-data
--
-- Then set the test clock to 10:00 on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 17:00+07', '{{D}} 18:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playerb@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4, 150000, timestamptz '{{D}} 09:00+07' from claim;
