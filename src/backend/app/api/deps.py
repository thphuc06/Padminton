"""Shared FastAPI dependencies of the API layer (Accounts & Access Control, PA3 Section 3.4).

Use them in every feature router:

    def handler(actor: CurrentActor): ...   # any logged-in user; 401 without a valid token
    def handler(actor: AdminActor): ...     # administrators only; 403 for players (NFR-11)

Ownership (e.g. "only the host of this post") is checked in the service with AccessPolicy.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Connection

from app.adapters.token_adapter import InvalidTokenError, TokenAdapter
from app.core.clock import Clock, get_clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import Unauthorized
from app.domain.policy_parameters import PolicyParameters, get_policy_parameters
from app.repositories.accounts import SqlAccountRepository
from app.repositories.board import SqlBoardRepository
from app.repositories.claims import SqlClaimRepository
from app.repositories.database import get_connection
from app.repositories.posts import SqlPostRepository
from app.repositories.unit_of_work import UnitOfWork
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository
from app.services.auth_service import AuthService
from app.services.claim_service import ClaimService
from app.services.ports import IdentityProvider, ImageStore
from app.services.profile_service import ProfileService
from app.services.recruitment_query_service import RecruitmentQueryService
from app.services.recruitment_service import RecruitmentService
from app.services.schedule_service import ScheduleService

_bearer = HTTPBearer(auto_error=False)
_ACCESS_POLICY = AccessPolicy()

# scope="function": the transaction commits before the response is sent, so a failed commit is
# answered with 500 and the client's next request sees the change. FastAPI's default for
# dependencies with yield commits after sending. Always take the connection through this alias.
DbConnection = Annotated[Connection, Depends(get_connection, scope="function")]


def get_token_adapter(request: Request) -> TokenAdapter:
    return request.app.state.token_adapter


def get_identity_provider(request: Request) -> IdentityProvider:
    return request.app.state.identity_provider


def get_access_policy() -> AccessPolicy:
    return _ACCESS_POLICY


def get_account_repository(connection: DbConnection) -> SqlAccountRepository:
    return SqlAccountRepository(connection)


def get_unit_of_work(connection: DbConnection) -> UnitOfWork:
    """One UnitOfWork per request: FastAPI caches it, so every service shares its lock order."""
    return UnitOfWork(connection)


def get_claim_service(
    connection: DbConnection,
    uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    parameters: Annotated[PolicyParameters, Depends(get_policy_parameters)],
) -> ClaimService:
    """Court Claims for every feature that writes a hold or a soft lock (F03, F05, F06)."""
    return ClaimService(
        SqlVenueRepository(connection),
        SqlCourtRepository(connection),
        SqlClaimRepository(connection),
        uow,
        parameters,
    )


def get_auth_service(
    identity: Annotated[IdentityProvider, Depends(get_identity_provider)],
    accounts: Annotated[SqlAccountRepository, Depends(get_account_repository)],
) -> AuthService:
    return AuthService(identity, accounts)


def get_profile_service(
    accounts: Annotated[SqlAccountRepository, Depends(get_account_repository)],
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ProfileService:
    return ProfileService(accounts, access, clock)


def get_schedule_service(
    connection: DbConnection,
    clock: Annotated[Clock, Depends(get_clock)],
    parameters: Annotated[PolicyParameters, Depends(get_policy_parameters)],
) -> ScheduleService:
    return ScheduleService(
        SqlVenueRepository(connection),
        SqlCourtRepository(connection),
        SqlClaimRepository(connection),
        clock,
        parameters,
    )


def get_current_account_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    adapter: Annotated[TokenAdapter, Depends(get_token_adapter)],
) -> UUID:
    """Return the account id of a valid Supabase JWT, or HTTP 401 (NFR-11)."""
    if credentials is None:
        raise Unauthorized("Not authenticated")
    try:
        return adapter.verify(credentials.credentials)
    except InvalidTokenError:
        raise Unauthorized("Invalid or expired token") from None


CurrentAccountId = Annotated[UUID, Depends(get_current_account_id)]


def get_current_actor(
    # Declared first: the token is checked (401) before a database connection is opened.
    account_id: CurrentAccountId,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> Actor:
    """The Actor of the request, with the role read from user_profiles (ADR-002, FR-03)."""
    return auth.load_actor(account_id)


CurrentActor = Annotated[Actor, Depends(get_current_actor)]


def require_admin(
    actor: CurrentActor, access: Annotated[AccessPolicy, Depends(get_access_policy)]
) -> Actor:
    access.require_role(actor, Role.ADMIN)
    return actor


AdminActor = Annotated[Actor, Depends(require_admin)]


def get_optional_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    adapter: Annotated[TokenAdapter, Depends(get_token_adapter)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> Actor | None:
    """For public endpoints that show more to a signed-in user (e.g. is_host on a post).

    No Authorization header: a guest (None). A header with an invalid token: 401, as on every
    protected endpoint, so a client never mistakes an expired session for a guest view.
    """
    if credentials is None:
        return None
    return auth.load_actor(get_current_account_id(credentials, adapter))


OptionalActor = Annotated[Actor | None, Depends(get_optional_actor)]


def get_image_store(request: Request) -> ImageStore:
    return request.app.state.image_store


def get_recruitment_service(
    connection: DbConnection,
    uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    claims: Annotated[ClaimService, Depends(get_claim_service)],
    images: Annotated[ImageStore, Depends(get_image_store)],
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: Annotated[Clock, Depends(get_clock)],
    parameters: Annotated[PolicyParameters, Depends(get_policy_parameters)],
) -> RecruitmentService:
    """F06 recruitment posts; shares the request's UnitOfWork with ClaimService."""
    return RecruitmentService(
        SqlPostRepository(connection),
        claims,
        SqlClaimRepository(connection),
        SqlVenueRepository(connection),
        images,
        uow,
        access,
        clock,
        parameters,
    )


def get_recruitment_query_service(
    connection: DbConnection, clock: Annotated[Clock, Depends(get_clock)]
) -> RecruitmentQueryService:
    """F07 recruitment board (read only)."""
    return RecruitmentQueryService(SqlBoardRepository(connection), clock)
