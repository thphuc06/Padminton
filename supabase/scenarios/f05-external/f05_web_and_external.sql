-- PA4 TC-52, TC-53 and TC-83 (F05, AC-04b, AC-21b-e, AC-25a-d): two Confirmed bookings on D.
--   W1 (ID 1): web booking by Player A, Court 1, 18:00-19:00, 4 people, VND 150,000.
--   E1 (ID 2): external booking entered by Admin 1 at 09:05 on D, source Telephone, customer
--              "Tran Van Nam", contact 0902222333 (no player account), Court 3, 18:00-19:00,
--              4 people, VND 150,000.
-- The cancellation deadline of both is 12:00:00 on D (C = 6 hours). Load it alone, from
-- src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/f05-external --confirm-test-data
--
-- Then set the test clock to 10:00:00 (TC-52) or 11:00:00 (TC-53, TC-83) on date D.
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
    where u.email = 'admin1@padminton.vn' and co.name = 'Court 3'
    returning id
)
insert into public.bookings
    (claim_id, source, headcount, total_price, confirmed_at, customer_name, customer_contact)
select id, 'telephone', 4, 150000, timestamptz '{{D}} 09:05+07', 'Tran Van Nam', '0902222333'
from claim;
