-- Read-only checks on the production database for #175 (TC-68 and TC-69).
-- Run them in the Supabase SQL editor of the production project. They only read: no row is
-- changed, and no password hash or personal data is returned (only counts, prefixes and costs).

-- TC-69 (NFR-10): every password is a bcrypt hash with a cost of at least 10.
-- Expected: accounts = bcrypt_hashes, no_password = 0, lowest_cost >= 10.
select count(*) as accounts,
       count(*) filter (where encrypted_password ~ '^[$]2[aby][$][0-9]{2}[$][./A-Za-z0-9]{53}$') as bcrypt_hashes,
       count(*) filter (where coalesce(encrypted_password, '') = '') as no_password,
       min(substring(encrypted_password from '^[$]2[aby][$]([0-9]{2})')::int) as lowest_cost,
       max(substring(encrypted_password from '^[$]2[aby][$]([0-9]{2})')::int) as highest_cost
from auth.users;

-- TC-69: the hash prefixes in use (algorithm and cost only, for example $2a$10$).
select substring(encrypted_password from 1 for 7) as prefix, count(*) as accounts
from auth.users
group by 1
order by 1;

-- TC-68 (NFR-09): record counts. Run this once before the API is left idle and once after
-- the first request has been served. Expected: the two results are the same.
select (select count(*) from auth.users) as accounts,
       (select count(*) from public.courts) as courts,
       (select count(*) from public.price_rules) as price_rules,
       (select count(*) from public.court_claims) as claims,
       (select count(*) from public.bookings) as bookings,
       (select count(*) from public.recruitment_posts) as posts,
       (select count(*) from public.join_requests) as join_requests,
       (select count(*) from public.notifications) as notifications,
       now() as checked_at;
