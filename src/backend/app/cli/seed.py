"""Seed the base configuration and the test accounts (PA4 Tables 2.5c and 2.5d).

    python -m app.cli.seed base-config --sql ../../supabase/seed.sql
    python -m app.cli.seed accounts
    python -m app.cli.seed reset --sql ../../supabase/seed.sql \
        --scenarios ../../supabase/scenarios --confirm-test-data    # local stack only
    python -m app.cli.seed purge-test-registrations [--apply]       # *@test.invalid accounts

Environment:
  DATABASE_URL               database of the target project (local stack or production)
  SUPABASE_URL               project URL, for the Auth Admin API
  SUPABASE_SERVICE_ROLE_KEY  server-only key (legacy JWT or sb_secret_...)
  TEST_ADMIN_PASSWORD        password of admin1 and admin2
  TEST_PLAYER_PASSWORD       password of playera ... playerf

Both commands are idempotent. Passwords are never printed or written to files (PA4 TM6).
Accounts are created through the Auth Admin API, like a registration through the API; the
trigger on auth.users creates the profile as a player, and this script then promotes the
administrators (BR-01: admins are provisioned, never self-registered).
"""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text


@dataclass(frozen=True)
class TestAccount:
    __test__ = False  # not a pytest test class

    email: str
    display_name: str
    phone: str | None
    skill_level: int | None
    is_admin: bool = False


# PA4 Table 2.5c. Skill: 1 Weak, 2 Below Average, 3 Average, 4 Above Average, 5 Good.
TEST_ACCOUNTS: tuple[TestAccount, ...] = (
    TestAccount("playera@padminton.vn", "Nguyen Van An", "0901000001", 3),
    TestAccount("playerb@padminton.vn", "Le Minh Khoa", "0901111222", 3),
    TestAccount("playerc@padminton.vn", "Tran Thi Cuc", "0901000003", 3),
    TestAccount("playerd@padminton.vn", "Pham Van Duc", "0901000004", 3),
    TestAccount("playere@padminton.vn", "Hoang Thi Em", "0901000005", 4),
    TestAccount("playerf@padminton.vn", "Dang Van Phong", "0901000006", 2),
    TestAccount("admin1@padminton.vn", "Admin 1", None, None, is_admin=True),
    TestAccount("admin2@padminton.vn", "Admin 2", None, None, is_admin=True),
)

# The profile trigger creates every account as a player, which needs a phone and a skill
# level (chk_player_profile). Administrators get these placeholders until they are promoted.
_ADMIN_PLACEHOLDER_PHONE = "0900000000"
_ADMIN_PLACEHOLDER_SKILL = 3


def require_env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"Missing environment variable {name}")
    return value


def check_password(name: str, password: str) -> None:
    """FR-01: at least 8 characters, with letters and digits."""
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise SystemExit(f"{name} must have at least 8 characters with letters and digits (FR-01)")


def sqlalchemy_url(url: str) -> str:
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def seed_base_config(sql_path: Path) -> None:
    engine = create_engine(sqlalchemy_url(require_env("DATABASE_URL")))
    with engine.begin() as connection:
        connection.exec_driver_sql(sql_path.read_text(encoding="utf-8"))
    print(f"Base configuration loaded from {sql_path.name}.")


class AuthAdmin:
    """Minimal client for the Supabase Auth Admin API."""

    def __init__(self, base_url: str, service_key: str) -> None:
        headers = {"apikey": service_key}
        if service_key.startswith("eyJ"):  # legacy JWT service_role key
            headers["Authorization"] = f"Bearer {service_key}"
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/auth/v1/admin", headers=headers, timeout=30
        )

    def find_user_id(self, email: str) -> str | None:
        page = 1
        while True:
            response = self._client.get("/users", params={"page": page, "per_page": 200})
            response.raise_for_status()
            users = response.json().get("users", [])
            for user in users:
                if user.get("email", "").lower() == email.lower():
                    return user["id"]
            if len(users) < 200:
                return None
            page += 1

    def upsert_user(self, account: TestAccount, password: str) -> tuple[str, bool]:
        metadata = {
            "display_name": account.display_name,
            "phone": account.phone or _ADMIN_PLACEHOLDER_PHONE,
            "skill_level": account.skill_level or _ADMIN_PLACEHOLDER_SKILL,
        }
        response = self._client.post(
            "/users",
            json={
                "email": account.email,
                "password": password,
                "email_confirm": True,
                "user_metadata": metadata,
            },
        )
        if response.status_code in (200, 201):
            return response.json()["id"], True
        if response.status_code == 422 or "already" in response.text:
            user_id = self.find_user_id(account.email)
            if user_id is None:
                raise SystemExit(f"{account.email}: exists but was not found")
            update = self._client.put(f"/users/{user_id}", json={"password": password})
            update.raise_for_status()
            return user_id, False
        raise SystemExit(f"{account.email}: Auth Admin API returned HTTP {response.status_code}")


def seed_accounts() -> None:
    admin_password = require_env("TEST_ADMIN_PASSWORD")
    player_password = require_env("TEST_PLAYER_PASSWORD")
    check_password("TEST_ADMIN_PASSWORD", admin_password)
    check_password("TEST_PLAYER_PASSWORD", player_password)

    auth = AuthAdmin(require_env("SUPABASE_URL"), require_env("SUPABASE_SERVICE_ROLE_KEY"))
    engine = create_engine(sqlalchemy_url(require_env("DATABASE_URL")))

    with engine.begin() as connection:
        for account in TEST_ACCOUNTS:
            password = admin_password if account.is_admin else player_password
            user_id, created = auth.upsert_user(account, password)
            connection.execute(
                text(
                    "update public.user_profiles"
                    " set display_name = :name, phone = :phone, skill_level = :skill,"
                    "     role = :role"
                    " where id = :id"
                ),
                {
                    "id": user_id,
                    "name": account.display_name,
                    "phone": account.phone,
                    "skill": account.skill_level,
                    "role": "admin" if account.is_admin else "player",
                },
            )
            action = "created" if created else "updated"
            role = "admin" if account.is_admin else "player"
            print(f"{account.email}: {action} ({role})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli.seed", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    base = commands.add_parser("base-config", help="load supabase/seed.sql")
    base.add_argument("--sql", type=Path, required=True)
    commands.add_parser("accounts", help="create or update the test accounts")
    reset = commands.add_parser(
        "reset", help="LOCAL STACK ONLY: empty application data and reload it"
    )
    reset.add_argument("--sql", type=Path, required=True, help="base configuration SQL")
    reset.add_argument("--scenarios", type=Path, help="directory of scenario *.sql files")
    reset.add_argument("--session-date", type=date.fromisoformat, help="YYYY-MM-DD; D = +7 days")
    reset.add_argument("--confirm-test-data", action="store_true", help="required safety flag")
    purge = commands.add_parser(
        "purge-test-registrations",
        help="remove *@test.invalid accounts and their data (dry run unless --apply)",
    )
    purge.add_argument("--apply", action="store_true", help="really delete")
    args = parser.parse_args(argv)

    if args.command == "base-config":
        seed_base_config(args.sql)
    elif args.command == "accounts":
        seed_accounts()
    elif args.command == "purge-test-registrations":
        from app.cli.purge import run  # local import: purge imports this module

        run(apply=args.apply)
    else:
        if not args.confirm_test_data:
            raise SystemExit("reset deletes data: pass --confirm-test-data (local stack only)")
        from app.cli.reset import reset_test_data  # local import: reset imports this module

        day_d = reset_test_data(args.sql, args.scenarios, args.session_date)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write(f"\nTest date **D = {day_d.isoformat()}** (session + 7 days).\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
