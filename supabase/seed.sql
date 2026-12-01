-- Base configuration (PA4 Table 2.5d). Idempotent: safe to run again on any environment.
--
-- Loaded automatically by `supabase db reset` (local stack, CI). On the hosted test and
-- production projects it is loaded by the bootstrap / reset scripts, never by deploy.yml.
-- Test accounts are created separately by `python -m app.cli.seed accounts`, because their
-- passwords come from environment variables (PA4 TM6).

-- One venue (BR-02). The name and address are fictional.
insert into public.venues (id, name, address, opening_time, closing_time, base_price)
values (
    1,
    'Padminton Badminton Center',
    '123 Sample Street, Ward 1, Ho Chi Minh City (fictional address)',
    '05:00',
    '22:00',   -- 17 one-hour slots
    120000     -- VND per slot outside peak periods
)
on conflict (id) do update
    set name         = excluded.name,
        address      = excluded.address,
        opening_time = excluded.opening_time,
        closing_time = excluded.closing_time,
        base_price   = excluded.base_price;

-- Peak price VND 150,000 for 17:00-21:00 (minutes of the day, [start, end)).
insert into public.price_rules (minutes, price)
values (int4range(17 * 60, 21 * 60), 150000)
on conflict do nothing;

-- Courts 1-4, all Active.
insert into public.courts (name, description, status)
values
    ('Court 1', 'Indoor court with wooden floor.', 'active'),
    ('Court 2', 'Indoor court with wooden floor.', 'active'),
    ('Court 3', 'Indoor court with synthetic floor.', 'active'),
    ('Court 4', 'Indoor court with synthetic floor.', 'active')
on conflict (name) do nothing;
