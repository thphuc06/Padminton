-- PA4 TC-47, TC-48 and TC-75 (F04, DT-2, AC-15, AC-16): two Confirmed bookings at 18:00 on D.
--   W1: web booking by Player A, Court 1, 18:00-19:00, VND 150,000.
--   E1: external booking entered by Admin 1 (source Telephone) for customer "Le Minh Khoa",
--       0901111222, Court 2, 18:00-19:00. Player B has the same name and phone (AC-16e).
-- The cancellation deadline is 12:00:00 on D (C = 6 hours). Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/f04-cancellation --confirm-test-data
--
-- Then set the test clock: 11:59:59 (TC-48), 12:00:00 (TC-75) or 12:00:01 (TC-47) on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4, 150000, timestamptz '{{D}} 09:00+07' from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:05+07'
    from auth.users u, public.courts co
    where u.email = 'admin1@padminton.vn' and co.name = 'Court 2'
    returning id
)
insert into public.bookings
    (claim_id, source, headcount, total_price, confirmed_at, customer_name, customer_contact)
select id, 'telephone', 4, 150000, timestamptz '{{D}} 09:05+07', 'Le Minh Khoa', '0901111222'
from claim;
