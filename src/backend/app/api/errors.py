"""One error format for every endpoint (API convention, see src/backend/README.md).

    {"error": {"code": "invalid_input", "message": "...",
               "fields": [{"field": "email", "code": "email_taken", "message": "..."}]}}

`code` values are stable: the web client maps them to Vietnamese text. Status codes:
401 unauthorized, 403 forbidden, 404 not_found, 409 conflict (and its specific codes such as
interval_taken), 413 image_too_large, 415 unsupported_image_type (NFR-03), 422 invalid_input
(both business validation and malformed requests), 500 save_failed (NFR-08, NFR-11). Any
unexpected exception is logged and answered with 500 internal_error, without internal details.
"""

import logging
from collections.abc import Iterable, Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain.errors import (
    Conflict,
    DomainError,
    FieldError,
    Forbidden,
    ImageTooLarge,
    InvalidInput,
    NotFound,
    PriceChanged,
    SaveFailed,
    Unauthorized,
    UnsupportedImageType,
)

logger = logging.getLogger(__name__)

_DOMAIN_STATUS: tuple[tuple[type[DomainError], int], ...] = (
    (Unauthorized, status.HTTP_401_UNAUTHORIZED),
    (Forbidden, status.HTTP_403_FORBIDDEN),
    (NotFound, status.HTTP_404_NOT_FOUND),
    (Conflict, status.HTTP_409_CONFLICT),
    (ImageTooLarge, status.HTTP_413_CONTENT_TOO_LARGE),
    (UnsupportedImageType, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE),
    (InvalidInput, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (SaveFailed, status.HTTP_500_INTERNAL_SERVER_ERROR),
)

_HTTP_CODES = {
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
}

# Request parts that FastAPI puts first in an error location; the field name follows.
_LOCATION_PREFIXES = {"body", "query", "path", "header", "cookie"}


def error_body(code: str, message: str, fields: Iterable[FieldError] = ()) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "fields": [{"field": f.field, "code": f.code, "message": f.message} for f in fields],
        }
    }


def _status_of(exc: DomainError) -> int:
    for error_type, status_code in _DOMAIN_STATUS:
        if isinstance(exc, error_type):
            return status_code
    return status.HTTP_400_BAD_REQUEST


def _bearer_challenge(status_code: int) -> dict[str, str] | None:
    return {"WWW-Authenticate": "Bearer"} if status_code == 401 else None


async def _domain_error(_: Request, exc: DomainError) -> JSONResponse:
    status_code = _status_of(exc)
    fields = exc.fields if isinstance(exc, InvalidInput) else ()
    body = error_body(exc.code, exc.message, fields)
    if isinstance(exc, PriceChanged):
        body["error"]["quote"] = {
            "total": exc.quote.total,
            "slot_prices": list(exc.quote.slot_prices),
            "peak_slots": list(exc.quote.peak_slots),
        }
    return JSONResponse(
        body,
        status_code=status_code,
        headers=_bearer_challenge(status_code),
    )


def _field_name(location: Sequence[int | str]) -> str:
    parts = list(location)
    if len(parts) > 1 and parts[0] in _LOCATION_PREFIXES:
        parts = parts[1:]
    return ".".join(str(part) for part in parts)


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        FieldError(_field_name(error.get("loc", ())), str(error.get("type")), str(error.get("msg")))
        for error in exc.errors()
    ]
    return JSONResponse(
        error_body(InvalidInput.code, "The submitted data is invalid.", fields),
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        error_body(_HTTP_CODES.get(exc.status_code, "http_error"), message),
        status_code=exc.status_code,
        headers=exc.headers or _bearer_challenge(exc.status_code),
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Any other exception: log it with its traceback, answer 500 in the same JSON shape."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        error_body("internal_error", "Something went wrong on the server. Please try again."),
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _http_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unexpected_error)
