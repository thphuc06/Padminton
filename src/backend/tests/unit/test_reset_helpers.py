from datetime import date

import pytest

from app.cli.reset import compute_test_date, render_scenario, require_local_target


def test_test_date_is_seven_days_after_the_session() -> None:
    assert compute_test_date(date(2026, 12, 4)) == date(2026, 12, 11)


def test_scenario_placeholders_become_iso_dates() -> None:
    sql = "tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07'), '{{D+1}}', '{{D+3}}'"
    assert render_scenario(sql, date(2026, 12, 31)) == (
        "tstzrange('2026-12-31 18:00+07', '2026-12-31 19:00+07'), '2027-01-01', '2027-01-03'"
    )


@pytest.mark.parametrize(
    ("database_url", "supabase_url"),
    [
        ("postgresql+psycopg://postgres:x@127.0.0.1:54322/postgres", "http://127.0.0.1:54321"),
        (
            "postgresql+psycopg://postgres:x@host.docker.internal:54322/postgres",
            "http://localhost:54321",
        ),
    ],
)
def test_reset_accepts_the_local_stack(database_url: str, supabase_url: str) -> None:
    require_local_target(database_url, supabase_url)


@pytest.mark.parametrize(
    ("database_url", "supabase_url"),
    [
        (
            "postgresql+psycopg://postgres.ref:x@aws-1-ap-southeast-1.pooler.supabase.com:5432/postgres",
            "https://ref.supabase.co",
        ),
        ("postgresql+psycopg://postgres:x@127.0.0.1:54322/postgres", "https://ref.supabase.co"),
    ],
)
def test_reset_refuses_hosted_projects(database_url: str, supabase_url: str) -> None:
    with pytest.raises(SystemExit, match="local Supabase stack"):
        require_local_target(database_url, supabase_url)
