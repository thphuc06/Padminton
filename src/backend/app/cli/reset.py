"""Reset the data of a LOCAL test session (PA4 Section 2.5, risk TR4).

The team runs one hosted environment only (production). System-test sessions that need the
test clock run on a laptop: local Supabase stack + `APP_ENV=test docker compose up`.

Empties the application tables and the test objects in the post-images bucket, reloads the
base configuration and the scenario data, and keeps the test accounts of PA4 Table 2.5c.
Accounts registered during tests (e.g. test20@padminton.vn) are removed so registration
cases can run again.

Test date D is the session date + 7 days (Asia/Ho_Chi_Minh), so every time a tester sets on
the test clock is later than the database clock. Scenario SQL files may use the
placeholders {{D}}, {{D+1}}, ... {{D+3}}, which are replaced by ISO dates (YYYY-MM-DD).

It deletes data, so it refuses to run without --confirm-test-data AND unless both
DATABASE_URL and SUPABASE_URL point at the local stack (require_local_target).
"""

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from sqlalchemy import Connection, create_engine, text

from app.cli.seed import TEST_ACCOUNTS, require_env, sqlalchemy_url
from app.core.clock import BUSINESS_TZ

BUCKET = "post-images"
TEST_DATE_OFFSET = timedelta(days=7)

# Child tables first; venues is deleted separately (no identity to restart).
APPLICATION_TABLES = (
    "public.notifications",
    "public.join_requests",
    "public.post_images",
    "public.recruitment_posts",
    "public.bookings",
    "public.soft_locks",
    "public.court_claims",
    "public.price_rules",
    "public.courts",
)

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "host.docker.internal"})

_PLACEHOLDER = re.compile(r"\{\{D(?:\+(\d+))?\}\}")


def require_local_target(database_url: str, supabase_url: str) -> None:
    """Refuse to reset anything that is not the local Supabase stack (never production)."""
    for name, url in (("DATABASE_URL", database_url), ("SUPABASE_URL", supabase_url)):
        host = urlsplit(url).hostname or ""
        if host not in LOCAL_HOSTS:
            raise SystemExit(
                f"reset only runs against the local Supabase stack; {name} points at {host!r}"
            )


def compute_test_date(session_date: date | None = None) -> date:
    """Test date D: the session date (today in Asia/Ho_Chi_Minh by default) + 7 days."""
    session = session_date or datetime.now(BUSINESS_TZ).date()
    return session + TEST_DATE_OFFSET


def render_scenario(sql: str, day_d: date) -> str:
    """Replace {{D}} and {{D+n}} with ISO dates."""

    def replace(match: re.Match[str]) -> str:
        offset = int(match.group(1) or 0)
        return (day_d + timedelta(days=offset)).isoformat()

    return _PLACEHOLDER.sub(replace, sql)


def clear_application_data(connection: Connection) -> None:
    connection.execute(text(f"truncate table {', '.join(APPLICATION_TABLES)} restart identity"))
    connection.execute(text("delete from public.venues"))
    keep = [account.email for account in TEST_ACCOUNTS]
    connection.execute(
        text(
            "delete from public.user_profiles where id in"
            " (select id from auth.users where email <> all(:keep))"
        ),
        {"keep": keep},
    )
    connection.execute(text("delete from auth.users where email <> all(:keep)"), {"keep": keep})


def clear_bucket(base_url: str, service_key: str) -> int:
    """Delete every object in the post-images bucket through the Storage API."""
    headers = {"apikey": service_key}
    if service_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {service_key}"
    client = httpx.Client(
        base_url=f"{base_url.rstrip('/')}/storage/v1", headers=headers, timeout=30
    )

    def list_paths(prefix: str) -> list[str]:
        response = client.post(
            f"/object/list/{BUCKET}", json={"prefix": prefix, "limit": 1000, "offset": 0}
        )
        response.raise_for_status()
        paths: list[str] = []
        for entry in response.json():
            path = f"{prefix}{entry['name']}"
            if entry.get("id") is None:  # a folder
                paths += list_paths(f"{path}/")
            else:
                paths.append(path)
        return paths

    paths = list_paths("")
    for start in range(0, len(paths), 100):
        batch = paths[start : start + 100]
        client.request("DELETE", f"/object/{BUCKET}", json={"prefixes": batch}).raise_for_status()
    return len(paths)


def reset_test_data(
    base_config_sql: Path, scenarios_dir: Path | None, session_date: date | None
) -> date:
    require_local_target(require_env("DATABASE_URL"), require_env("SUPABASE_URL"))
    day_d = compute_test_date(session_date)
    engine = create_engine(sqlalchemy_url(require_env("DATABASE_URL")))
    with engine.begin() as connection:
        clear_application_data(connection)
        connection.exec_driver_sql(base_config_sql.read_text(encoding="utf-8"))
        loaded = []
        if scenarios_dir and scenarios_dir.is_dir():
            for path in sorted(scenarios_dir.glob("*.sql")):
                sql = render_scenario(path.read_text(encoding="utf-8"), day_d)
                connection.exec_driver_sql(sql)
                loaded.append(path.name)
    removed = clear_bucket(require_env("SUPABASE_URL"), require_env("SUPABASE_SERVICE_ROLE_KEY"))

    print("Application tables emptied; test accounts kept.")
    print(f"Removed {removed} object(s) from {BUCKET}.")
    print(f"Base configuration reloaded from {base_config_sql.name}.")
    print(f"Scenario files: {', '.join(loaded) if loaded else 'none'}.")
    print(f"Test date D = {day_d.isoformat()}")
    return day_d
