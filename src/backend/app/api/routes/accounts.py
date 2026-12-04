"""F01 Accounts and authorization: UC-01 register, UC-13 own profile (FR-01-FR-06).

Log in (UC-02) and log out (UC-03) run between the web client and Supabase Auth; the API only
verifies the JWT on each protected request (ADR-002).

Request bodies forbid unknown fields, so a client cannot slip a `role` into registration or a
profile update (NFR-11, TC-10). Values use strict types: "3" is not a skill level, true is not 1.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from app.api.deps import CurrentActor, get_auth_service, get_profile_service
from app.core.clock import BUSINESS_TZ
from app.domain.account import AccountProfile
from app.domain.enums import Role, SkillLevel
from app.services.auth_service import AuthService
from app.services.profile_service import ProfileService

router = APIRouter(tags=["accounts"])


class RegisterRequest(BaseModel):
    """FR-01, FR-02. Every field is checked by the service, which reports all errors at once."""

    model_config = ConfigDict(extra="forbid")

    email: StrictStr | None = None
    password: StrictStr | None = None
    display_name: StrictStr | None = None
    phone: StrictStr | None = None
    skill_level: StrictInt | None = None


class ProfileUpdateRequest(BaseModel):
    """FR-06: send only the fields to change; a sent field must be valid (AC-52)."""

    model_config = ConfigDict(extra="forbid")

    phone: StrictStr | None = None
    skill_level: StrictInt | None = None


class ProfileOut(BaseModel):
    """The caller's own profile (ProfileView, self-only). Never contains password data."""

    id: UUID
    email: str
    display_name: str
    role: Role
    phone: str | None
    skill_level: SkillLevel | None
    created_at: datetime

    @classmethod
    def of(cls, profile: AccountProfile) -> "ProfileOut":
        return cls(
            id=profile.account_id,
            email=profile.email,
            display_name=profile.display_name,
            role=profile.role,
            phone=profile.phone,
            skill_level=profile.skill_level,
            created_at=profile.created_at.astimezone(BUSINESS_TZ),
        )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
ProfileServiceDep = Annotated[ProfileService, Depends(get_profile_service)]


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, auth: AuthServiceDep) -> ProfileOut:
    """UC-01: create a player account. Public; administrators are never created here."""
    profile = auth.register(
        email=body.email,
        password=body.password,
        display_name=body.display_name,
        phone=body.phone,
        skill_level=body.skill_level,
    )
    return ProfileOut.of(profile)


@router.get("/me")
def read_own_profile(actor: CurrentActor, profiles: ProfileServiceDep) -> ProfileOut:
    """The signed-in user's profile and role (used by the web client after log-in, FR-03)."""
    return ProfileOut.of(profiles.get_own_profile(actor))


@router.patch("/me/profile")
def update_own_profile(
    body: ProfileUpdateRequest, actor: CurrentActor, profiles: ProfileServiceDep
) -> ProfileOut:
    """UC-13: change the own contact phone and/or self-reported skill level (players only)."""
    changes = {name: getattr(body, name) for name in body.model_fields_set}
    return ProfileOut.of(profiles.update_own_profile(actor, changes))
