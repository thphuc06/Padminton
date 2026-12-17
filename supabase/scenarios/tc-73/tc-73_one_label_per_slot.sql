-- PA4 TC-73 (F02, AC-07): Court 1 on date D has, one slot each,
--   14:00-15:00: a valid recruitment hold from Player A's post, deadline 13:00:00 on D.
--                Inserted directly: BR-07 would end a hold for 14:00 at start - 6 h = 08:00,
--                so the API cannot create a hold that is still valid at 10:30 (spec 4.2.15);
--   15:00-16:00: a valid soft lock of Player B, created during the run through the API at 10:25
--                (a soft lock must be issued by the server clock), expires 10:40;
--   16:00-17:00: a Confirmed web booking of Player C, VND 120,000;
--   17:00-18:00: a Confirmed external booking entered by Admin 1 for the customer
--                "Nguyễn Văn An", phone 0901 234 567, VND 150,000.
-- 09:00-10:00 (already past) and 11:00-12:00 have no claim.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-73 --confirm-test-data
--
-- Then set the test clock to 10:25:00 on date D, start Player B's soft lock, and set 10:30:00.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 14:00+07', '{{D}} 15:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 13:00+07', timestamptz '{{D}} 08:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, created_at)
select id, 'Afternoon singles', 'Scenario data for TC-73.', 3, 5, 2, 2,
       timestamptz '{{D}} 08:00+07'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 16:00+07', '{{D}} 17:00+07', '[)'), 'booking',
           timestamptz '{{D}} 08:10+07'
    from auth.users u, public.courts co
    where u.email = 'playerc@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4, 120000, timestamptz '{{D}} 08:10+07'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 17:00+07', '{{D}} 18:00+07', '[)'), 'booking',
           timestamptz '{{D}} 08:20+07'
    from auth.users u, public.courts co
    where u.email = 'admin1@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings
    (claim_id, source, headcount, total_price, confirmed_at, customer_name, customer_contact)
select id, 'telephone', 4, 150000, timestamptz '{{D}} 08:20+07', 'Nguyễn Văn An', '0901 234 567'
from claim;
