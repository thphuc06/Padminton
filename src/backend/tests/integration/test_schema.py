"""Schema checks against the local Supabase stack (PA3 Section 5, PA4 Table 2.6).

Every test runs in a transaction that is rolled back.
"""

import os
from datetime import datetime, timedelta

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app.cli.seed import TEST_ACCOUNTS
from app.core.clock import BUSINESS_TZ
from tests.integration.conftest import court_id, create_player

pytestmark = pytest.mark.db

DAY_D = datetime(2026, 12, 8, tzinfo=BUSINESS_TZ)


def at(hour: int, day: datetime = DAY_D) -> datetime:
    return day.replace(hour=hour)


def insert_claim(
    db: Connection,
    *,
    owner: object,
    court: int,
    start: datetime,
    end: datetime,
    kind: str = "booking",
    status: str = "active",
    expires_at: datetime | None = None,
    created_at: datetime | None = None,
) -> int:
    return db.execute(
        text(
            "insert into public.court_claims"
            " (court_id, owner_id, period, kind, status, expires_at, created_at)"
            " values (:court, :owner, tstzrange(:start, :end, '[)'), :kind, :status,"
            "         :expires_at, :created_at)"
            " returning id"
        ),
        {
            "court": court,
            "owner": owner,
            "start": start,
            "end": end,
            "kind": kind,
            "status": status,
            "expires_at": expires_at,
            "created_at": created_at or at(7),
        },
    ).scalar_one()


def violates(db: Connection, constraint: str, statement) -> bool:
    """Run statement in a savepoint and report whether it failed on `constraint`."""
    savepoint = db.begin_nested()
    try:
        statement()
    except IntegrityError as error:
        savepoint.rollback()
        return constraint in str(error.orig)
    savepoint.rollback()
    return False


# --- ADR-003: ex_court_claims_no_overlap --------------------------------------------------


def test_overlapping_active_claims_are_rejected(db: Connection) -> None:
    player_a, player_b = create_player(db), create_player(db)
    court = court_id(db, "Court 1")
    insert_claim(db, owner=player_a, court=court, start=at(18), end=at(19))

    assert violates(
        db,
        "ex_court_claims_no_overlap",
        lambda: insert_claim(db, owner=player_b, court=court, start=at(18), end=at(20)),
    )
    # A soft lock is rejected in the same way (BR-04: one claim of any kind per interval).
    assert violates(
        db,
        "ex_court_claims_no_overlap",
        lambda: insert_claim(
            db,
            owner=player_b,
            court=court,
            start=at(17),
            end=at(19),
            kind="soft_lock",
            expires_at=at(7) + timedelta(minutes=15),
        ),
    )


def test_adjacent_intervals_and_other_courts_do_not_conflict(db: Connection) -> None:
    # TC-85: a new interval may start exactly when another booking ends (half-open [start, end)).
    player = create_player(db)
    court_1, court_2 = court_id(db, "Court 1"), court_id(db, "Court 2")
    insert_claim(db, owner=player, court=court_1, start=at(16), end=at(17))
    insert_claim(db, owner=player, court=court_1, start=at(17), end=at(18))
    insert_claim(db, owner=player, court=court_2, start=at(16), end=at(18))


def test_inactive_claims_do_not_block_the_interval(db: Connection) -> None:
    player = create_player(db)
    court = court_id(db, "Court 3")
    claim = insert_claim(
        db,
        owner=player,
        court=court,
        start=at(18),
        end=at(19),
        kind="temporary_hold",
        expires_at=at(13),
    )
    db.execute(
        text("update public.court_claims set status = 'expired' where id = :id"), {"id": claim}
    )
    insert_claim(db, owner=player, court=court, start=at(18), end=at(19))


@pytest.mark.parametrize(
    ("constraint", "values"),
    [
        ("chk_claim_whole_slots", {"start": at(18) + timedelta(minutes=30), "end": at(19)}),
        ("chk_claim_expiry_by_kind", {"kind": "booking", "expires_at": at(12)}),
        ("chk_claim_expiry_by_kind", {"kind": "temporary_hold", "expires_at": None}),
        ("chk_claim_expiry_window", {"kind": "soft_lock", "expires_at": at(19)}),
        ("chk_claim_status_by_kind", {"kind": "booking", "status": "expired"}),
    ],
)
def test_claim_check_constraints(db: Connection, constraint: str, values: dict) -> None:
    player = create_player(db)
    arguments = {"owner": player, "court": court_id(db, "Court 4"), "start": at(18), "end": at(19)}
    arguments.update(values)
    assert violates(db, constraint, lambda: insert_claim(db, **arguments))


def test_approvals_never_exceed_the_target(db: Connection) -> None:
    player = create_player(db)
    hold = insert_claim(
        db,
        owner=player,
        court=court_id(db, "Court 2"),
        start=at(19),
        end=at(20),
        kind="temporary_hold",
        expires_at=at(13),
    )
    post_id = db.execute(
        text(
            "insert into public.recruitment_posts"
            " (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places)"
            " values (:claim, 'Evening doubles', 3, 5, 2, 2) returning id"
        ),
        {"claim": hold},
    ).scalar_one()
    assert violates(
        db,
        "chk_post_q_le_a",
        lambda: db.execute(
            text("update public.recruitment_posts set approved_headcount = 3 where id = :id"),
            {"id": post_id},
        ),
    )


# --- ADR-002: profile trigger --------------------------------------------------------------


def test_new_identity_gets_a_player_profile_and_role_metadata_is_ignored(db: Connection) -> None:
    user_id = create_player(db, display_name="Mallory", metadata_role="admin")
    role, name = db.execute(
        text("select role, display_name from public.user_profiles where id = :id"), {"id": user_id}
    ).one()
    assert (role, name) == ("player", "Mallory")


# --- DG-03: Row Level Security ---------------------------------------------------------------


def test_rls_hides_application_tables_from_the_anon_role(db: Connection) -> None:
    tables = db.execute(
        text("select tablename from pg_tables where schemaname = 'public' and not rowsecurity")
    ).scalars()
    assert list(tables) == []

    db.execute(text("set local role anon"))
    assert db.execute(text("select count(*) from public.courts")).scalar_one() == 0
    assert db.execute(text("select count(*) from public.venues")).scalar_one() == 0


# --- Base configuration (PA4 Table 2.5d) and storage (BR-17) ------------------------------------


def test_base_configuration_is_seeded(db: Connection) -> None:
    venue = db.execute(
        text("select opening_time, closing_time, base_price from public.venues")
    ).one()
    assert (str(venue.opening_time), str(venue.closing_time), venue.base_price) == (
        "05:00:00",
        "22:00:00",
        120000,
    )
    peak = db.execute(text("select lower(minutes), upper(minutes), price from public.price_rules"))
    assert peak.all() == [(17 * 60, 21 * 60, 150000)]
    courts = db.execute(text("select name, status from public.courts order by name")).all()
    assert courts == [(f"Court {n}", "active") for n in range(1, 5)]


def test_post_images_bucket_limits(db: Connection) -> None:
    bucket = db.execute(
        text(
            "select public, file_size_limit, allowed_mime_types"
            " from storage.buckets where id = 'post-images'"
        )
    ).one()
    assert bucket.public is True
    assert bucket.file_size_limit == 5_242_880
    assert sorted(bucket.allowed_mime_types) == ["image/jpeg", "image/png"]


def test_test_accounts_are_seeded(db: Connection) -> None:
    rows = dict(
        db.execute(
            text(
                "select u.email, p.role from auth.users u"
                " join public.user_profiles p on p.id = u.id"
                " where u.email like '%@padminton.vn'"
            )
        ).all()
    )
    if not rows and os.environ.get("REQUIRE_DB") != "1":
        pytest.skip("test accounts not seeded; run `python -m app.cli.seed accounts`")
    expected = {a.email: ("admin" if a.is_admin else "player") for a in TEST_ACCOUNTS}
    assert rows == expected


# --- Test-environment reset (PA4 Section 2.5, TR4) --------------------------------------------


def test_reset_empties_application_data_and_keeps_test_accounts(db: Connection) -> None:
    from app.cli.reset import clear_application_data

    extra_user = create_player(db, display_name="Registered During Test")
    insert_claim(db, owner=extra_user, court=court_id(db, "Court 1"), start=at(18), end=at(19))
    test_emails = {a.email for a in TEST_ACCOUNTS}
    before = db.execute(
        text("select count(*) from auth.users where email = any(:emails)"),
        {"emails": list(test_emails)},
    ).scalar_one()

    clear_application_data(db)

    for table in ("court_claims", "courts", "venues", "price_rules"):
        assert db.execute(text(f"select count(*) from public.{table}")).scalar_one() == 0  # noqa: S608
    assert (
        db.execute(
            text("select count(*) from auth.users where id = :id"), {"id": extra_user}
        ).scalar_one()
        == 0
    )
    after = db.execute(
        text("select count(*) from auth.users where email = any(:emails)"),
        {"emails": list(test_emails)},
    ).scalar_one()
    assert after == before


# --- Purge of *@test.invalid registrations (production-only setup) ----------------------------


def test_purge_removes_test_registrations_and_their_data(db: Connection) -> None:
    from app.cli.purge import purge_test_registrations

    host = create_player(db, display_name="Preview Host")  # e-mail ends in @test.invalid
    hold = insert_claim(
        db,
        owner=host,
        court=court_id(db, "Court 2"),
        start=at(19),
        end=at(20),
        kind="temporary_hold",
        expires_at=at(13),
    )
    post_id = db.execute(
        text(
            "insert into public.recruitment_posts"
            " (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places)"
            " values (:claim, 'Preview post', 3, 5, 2, 2) returning id"
        ),
        {"claim": hold},
    ).scalar_one()
    db.execute(
        text(
            "insert into public.post_images (post_id, position, storage_path, content_type,"
            " size_bytes) values (:post, 1, 'posts/preview/a.jpg', 'image/jpeg', 10)"
        ),
        {"post": post_id},
    )
    booking = insert_claim(db, owner=host, court=court_id(db, "Court 3"), start=at(18), end=at(19))
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price)"
            " values (:id, 'web', 2, 150000)"
        ),
        {"id": booking},
    )
    keep = db.execute(text("select count(*) from auth.users where email like '%@padminton.vn'"))
    keep_count = keep.scalar_one()

    report = purge_test_registrations(db)

    assert report.counts["auth.users"] >= 1
    assert report.storage_paths == ["posts/preview/a.jpg"]
    for table, column, value in (
        ("auth.users", "id", host),
        ("public.court_claims", "owner_id", host),
        ("public.recruitment_posts", "id", post_id),
        ("public.bookings", "claim_id", booking),
    ):
        count = db.execute(
            text(f"select count(*) from {table} where {column} = :v"),  # noqa: S608
            {"v": value},
        ).scalar_one()
        assert count == 0, table
    after = db.execute(text("select count(*) from auth.users where email like '%@padminton.vn'"))
    assert after.scalar_one() == keep_count
