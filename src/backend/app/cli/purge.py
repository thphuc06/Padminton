"""Remove test registrations from production before a demo.

PR previews on Vercel call the production API, so accounts registered while testing them
are real rows in production. The team rule: register only with addresses ending in
@test.invalid (a reserved domain that can never receive mail). This command removes those
accounts and everything they own (claims, bookings, soft locks, posts, images, join requests,
notifications). The 8 test accounts (@padminton.vn) and administrators are never touched.

Dry run by default; pass --apply to delete. Everything is deleted in one transaction.
"""

from dataclasses import dataclass, field

import httpx
from sqlalchemy import Connection, create_engine, text

from app.cli.seed import require_env, sqlalchemy_url

TEST_EMAIL_PATTERN = "%@test.invalid"
BUCKET = "post-images"

_TARGET_USERS = """
    select u.id from auth.users u
    left join public.user_profiles p on p.id = u.id
    where u.email ilike :pattern and coalesce(p.role, 'player') <> 'admin'
"""


@dataclass
class PurgeReport:
    counts: dict[str, int] = field(default_factory=dict)
    storage_paths: list[str] = field(default_factory=list)

    def print(self, applied: bool) -> None:
        verb = "Deleted" if applied else "Would delete"
        for table, count in self.counts.items():
            print(f"{verb} {count} row(s) from {table}")
        print(f"{verb} {len(self.storage_paths)} object(s) from {BUCKET}")


def purge_test_registrations(connection: Connection) -> PurgeReport:
    """Delete test registrations inside the caller's transaction and report what was removed."""
    params = {"pattern": TEST_EMAIL_PATTERN}
    users = list(connection.execute(text(_TARGET_USERS), params).scalars())
    claims = list(
        connection.execute(
            text("select id from public.court_claims where owner_id = any(:users)"),
            {"users": users},
        ).scalars()
    )
    posts = list(
        connection.execute(
            text("select id from public.recruitment_posts where claim_id = any(:claims)"),
            {"claims": claims},
        ).scalars()
    )
    foreign_cancellations = connection.execute(
        text(
            "select count(*) from public.bookings"
            " where canceled_by = any(:users) and not (claim_id = any(:claims))"
        ),
        {"users": users, "claims": claims},
    ).scalar_one()
    if foreign_cancellations:
        raise SystemExit(
            f"{foreign_cancellations} booking(s) of other users were canceled by a test "
            "account; resolve them by hand before purging."
        )

    report = PurgeReport()
    report.storage_paths = list(
        connection.execute(
            text("select storage_path from public.post_images where post_id = any(:posts)"),
            {"posts": posts},
        ).scalars()
    )
    ids = {"users": users, "claims": claims, "posts": posts}
    statements = [
        (
            "public.notifications",
            "delete from public.notifications where recipient_id = any(:users)"
            " or booking_claim_id = any(:claims)"
            " or join_request_id in (select id from public.join_requests"
            "   where requester_id = any(:users) or post_id = any(:posts))",
        ),
        (
            "public.join_requests",
            "delete from public.join_requests"
            " where requester_id = any(:users) or post_id = any(:posts)",
        ),
        ("public.post_images", "delete from public.post_images where post_id = any(:posts)"),
        ("public.recruitment_posts", "delete from public.recruitment_posts where id = any(:posts)"),
        ("public.bookings", "delete from public.bookings where claim_id = any(:claims)"),
        ("public.soft_locks", "delete from public.soft_locks where claim_id = any(:claims)"),
        ("public.court_claims", "delete from public.court_claims where id = any(:claims)"),
        ("public.user_profiles", "delete from public.user_profiles where id = any(:users)"),
        ("auth.users", "delete from auth.users where id = any(:users)"),
    ]
    for table, statement in statements:
        report.counts[table] = connection.execute(text(statement), ids).rowcount
    return report


def delete_storage_objects(paths: list[str]) -> None:
    if not paths:
        return
    service_key = require_env("SUPABASE_SERVICE_ROLE_KEY")
    headers = {"apikey": service_key}
    if service_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {service_key}"
    base = require_env("SUPABASE_URL").rstrip("/")
    with httpx.Client(base_url=f"{base}/storage/v1", headers=headers, timeout=30) as client:
        for start in range(0, len(paths), 100):
            client.request(
                "DELETE", f"/object/{BUCKET}", json={"prefixes": paths[start : start + 100]}
            ).raise_for_status()


def run(apply: bool) -> None:
    engine = create_engine(sqlalchemy_url(require_env("DATABASE_URL")))
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            report = purge_test_registrations(connection)
            if apply:
                transaction.commit()
            else:
                transaction.rollback()
        except BaseException:
            transaction.rollback()
            raise
    if apply:
        delete_storage_objects(report.storage_paths)
    report.print(applied=apply)
    if not apply:
        print("Dry run: nothing was deleted. Pass --apply to delete.")
