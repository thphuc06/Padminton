-- PA4 TC-82 (F05, AC-21a): date D has, on independent intervals,
--   two Confirmed web bookings: Player A, Court 1, 16:00-17:00, 4 people, VND 120,000;
--                               Player B, Court 1, 18:00-19:00, 2 people, VND 150,000;
--   one Confirmed external booking: Court 2, 18:00-19:00, source Counter, customer
--                                   "Tran Van Nam", 6 people, VND 150,000, entered by Admin 1;
--   one Canceled booking: Player C, Court 2, 16:00-17:00, canceled by Player C at 09:30;
--   one valid recruitment hold: Player A's post, Court 3, 19:00-21:00, deadline 13:00:00;
--   one valid soft lock: Player D, Court 4, 18:00-19:00, created during the run through the API
--                        (a soft lock must be issued by the server clock).
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-82 --confirm-test-data
--
-- Then set the test clock to 10:00:00 on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange(w.starts, w.ends, '[)'), 'booking', timestamptz '{{D}} 08:00+07'
    from (values
            ('playera@padminton.vn', timestamptz '{{D}} 16:00+07', timestamptz '{{D}} 17:00+07'),
            ('playerb@padminton.vn', timestamptz '{{D}} 18:00+07', timestamptz '{{D}} 19:00+07')
         ) as w (email, starts, ends)
    join auth.users u on u.email = w.email
    join public.courts co on co.name = 'Court 1'
    returning id, lower(period) as starts
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web',
       case when starts = timestamptz '{{D}} 16:00+07' then 4 else 2 end,
       case when starts = timestamptz '{{D}} 16:00+07' then 120000 else 150000 end,
       timestamptz '{{D}} 08:00+07'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'booking',
           timestamptz '{{D}} 08:30+07'
    from auth.users u, public.courts co
    where u.email = 'admin1@padminton.vn' and co.name = 'Court 2'
    returning id
)
insert into public.bookings
    (claim_id, source, headcount, total_price, confirmed_at, customer_name, customer_contact)
select id, 'counter', 6, 150000, timestamptz '{{D}} 08:30+07', 'Tran Van Nam', '0902222333'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, status, created_at)
    select co.id, u.id, tstzrange('{{D}} 16:00+07', '{{D}} 17:00+07', '[)'), 'booking', 'canceled',
           timestamptz '{{D}} 08:45+07'
    from auth.users u, public.courts co
    where u.email = 'playerc@padminton.vn' and co.name = 'Court 2'
    returning id, owner_id
)
insert into public.bookings
    (claim_id, source, headcount, total_price, confirmed_at, canceled_at, canceled_by)
select id, 'web', 3, 120000, timestamptz '{{D}} 08:45+07', timestamptz '{{D}} 09:30+07', owner_id
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 19:00+07', '{{D}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 13:00+07', timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 3'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, created_at)
select id, 'Post Q - Evening doubles', 'Scenario data for TC-82.', 3, 5, 4, 2,
       timestamptz '{{D}} 09:00+07'
from claim;
