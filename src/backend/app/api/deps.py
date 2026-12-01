"""Shared FastAPI dependencies of the API layer (Accounts & Access Control, PA3 Section 3.4)."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.adapters.token_adapter import InvalidTokenError, TokenAdapter

_bearer = HTTPBearer(auto_error=False)


def get_token_adapter(request: Request) -> TokenAdapter:
    return request.app.state.token_adapter


def get_current_account_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    adapter: Annotated[TokenAdapter, Depends(get_token_adapter)],
) -> UUID:
    """Return the verified account id, or HTTP 401 (NFR-11).

    TODO(F01): load the Actor (account id + role from user_profiles, never from the token)
    and add role/ownership checks in AccessPolicy; those return HTTP 403.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return adapter.verify(credentials.credentials)
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


CurrentAccountId = Annotated[UUID, Depends(get_current_account_id)]
