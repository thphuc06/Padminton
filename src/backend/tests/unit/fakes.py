"""In-memory fakes of the service ports (docs/test/test-conventions.md, "Unit tests")."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from app.domain.account import AccountProfile, Registration
from app.domain.enums import Role, SkillLevel
from app.domain.schedule import CourtOccupancy
from app.domain.venue import Court, VenueConfig
from app.services.ports import EmailAlreadyRegistered


class FakeAccounts:
    """AccountRepository over a dict; records every update for assertions."""

    def __init__(self) -> None:
        self.profiles: dict[UUID, AccountProfile] = {}
        self.updates: list[dict[str, object]] = []

    def add(self, profile: AccountProfile) -> AccountProfile:
        self.profiles[profile.account_id] = profile
        return profile

    def get_role(self, account_id: UUID) -> Role | None:
        profile = self.profiles.get(account_id)
        return profile.role if profile else None

    def get_profile(self, account_id: UUID) -> AccountProfile | None:
        return self.profiles.get(account_id)

    def update_profile(
        self,
        account_id: UUID,
        *,
        phone: str | None,
        skill_level: SkillLevel | None,
        updated_at: datetime,
    ) -> None:
        self.updates.append(
            {"id": account_id, "phone": phone, "skill_level": skill_level, "at": updated_at}
        )
        current = self.profiles[account_id]
        self.profiles[account_id] = replace(
            current,
            phone=phone if phone is not None else current.phone,
            skill_level=skill_level if skill_level is not None else current.skill_level,
        )


class FakeIdentityProvider:
    """IdentityProvider that behaves like Supabase Auth plus the profile trigger."""

    def __init__(self, accounts: FakeAccounts, created_at: datetime) -> None:
        self._accounts = accounts
        self._created_at = created_at
        self.calls: list[Registration] = []
        self.fail_with: Exception | None = None
        self.create_profile = True

    def create_identity(self, registration: Registration) -> UUID:
        self.calls.append(registration)
        if self.fail_with is not None:
            raise self.fail_with
        if any(p.email == registration.email for p in self._accounts.profiles.values()):
            raise EmailAlreadyRegistered("email_exists")
        account_id = uuid4()
        if self.create_profile:
            self._accounts.add(
                AccountProfile(
                    account_id=account_id,
                    email=registration.email,
                    display_name=registration.display_name,
                    role=Role.PLAYER,  # the trigger never reads a role from the client
                    phone=registration.phone,
                    skill_level=registration.skill_level,
                    created_at=self._created_at,
                )
            )
        return account_id


def player(created_at: datetime, *, role: Role = Role.PLAYER) -> AccountProfile:
    return AccountProfile(
        account_id=uuid4(),
        email="lan.anh@example.com",
        display_name="Lan Anh",
        role=role,
        phone="0901000001" if role is Role.PLAYER else None,
        skill_level=SkillLevel.AVERAGE if role is Role.PLAYER else None,
        created_at=created_at,
    )


class FakeVenues:
    def __init__(self, venue: VenueConfig | None) -> None:
        self.venue = venue

    def get_venue(self) -> VenueConfig | None:
        return self.venue


class FakeCourts:
    def __init__(self, courts: list[Court]) -> None:
        self.courts = courts

    def list_courts(self) -> list[Court]:
        return list(self.courts)

    def get_court(self, court_id: int) -> Court | None:
        return next((c for c in self.courts if c.id == court_id), None)


class FakeClaims:
    """ClaimRepository over a list; records every query window for assertions."""

    def __init__(self, occupancies: list[CourtOccupancy] | None = None) -> None:
        self.occupancies = occupancies or []
        self.queries: list[tuple[list[int], datetime, datetime]] = []

    def list_occupancies(
        self, court_ids: Sequence[int], start: datetime, end: datetime
    ) -> list[CourtOccupancy]:
        self.queries.append((list(court_ids), start, end))
        return [
            o
            for o in self.occupancies
            if o.court_id in court_ids and o.start < end and start < o.end
        ]
