"""SqlAccountRepository: user_profiles (+ e-mail from auth.users) (PA3 Section 5.2.1).

The API connects as the table owner, so it reads the profile and the identity e-mail
directly. Row Level Security without policies keeps the same data closed to the Data API.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, text

from app.domain.account import AccountProfile
from app.domain.enums import Role, SkillLevel

_SELECT_PROFILE = text(
    "select p.id, u.email, p.display_name, p.role, p.phone, p.skill_level, p.created_at"
    " from public.user_profiles p join auth.users u on u.id = p.id"
    " where p.id = :id"
)

# None keeps the current value; the service has already rejected an empty phone.
_UPDATE_PROFILE = text(
    "update public.user_profiles"
    " set phone = coalesce(cast(:phone as varchar(20)), phone),"
    "     skill_level = coalesce(cast(:skill_level as smallint), skill_level),"
    "     updated_at = :updated_at"
    " where id = :id"
)


class SqlAccountRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def get_role(self, account_id: UUID) -> Role | None:
        role = self._connection.execute(
            text("select role from public.user_profiles where id = :id"), {"id": account_id}
        ).scalar_one_or_none()
        return Role(role) if role is not None else None

    def get_profile(self, account_id: UUID) -> AccountProfile | None:
        row = self._connection.execute(_SELECT_PROFILE, {"id": account_id}).one_or_none()
        if row is None:
            return None
        return AccountProfile(
            account_id=row.id,
            email=row.email,
            display_name=row.display_name,
            role=Role(row.role),
            phone=row.phone,
            skill_level=SkillLevel(row.skill_level) if row.skill_level is not None else None,
            created_at=row.created_at,
        )

    def update_profile(
        self,
        account_id: UUID,
        *,
        phone: str | None,
        skill_level: SkillLevel | None,
        updated_at: datetime,
    ) -> None:
        self._connection.execute(
            _UPDATE_PROFILE,
            {
                "id": account_id,
                "phone": phone,
                "skill_level": int(skill_level) if skill_level is not None else None,
                "updated_at": updated_at,
            },
        )
