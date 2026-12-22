"""Safe shared error serialization and OpenAPI response declarations."""

import re
from typing import Any
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import JSONResponse

from .common import ApiError, ConflictDetails, ErrorEnvelope, FieldError

PUBLIC_ERRORS = {
    400: ("BAD_REQUEST", "The request is malformed."),
    401: ("UNAUTHENTICATED", "Sign in to continue."),
    403: ("FORBIDDEN", "Request is not permitted."),
    404: ("NOT_FOUND", "Requested resource is unavailable."),
    405: ("METHOD_NOT_ALLOWED", "Request method is not permitted."),
    408: ("REQUEST_TIMEOUT", "The request body did not arrive in time."),
    409: ("CONFLICT", "The request conflicts with the current resource state."),
    413: ("PAYLOAD_TOO_LARGE", "The request body exceeds the allowed size."),
    422: ("INVALID_REQUEST", "Request validation failed."),
    429: ("RATE_LIMITED", "Too many requests. Try again later."),
    500: ("INTERNAL_ERROR", "The service encountered an unexpected error."),
    501: ("FEATURE_UNAVAILABLE", "This feature is unavailable."),
    503: ("SERVICE_UNAVAILABLE", "The service is temporarily unavailable."),
}
FIELD_MESSAGES = {
    "missing": "A required field is missing.",
    "extra_forbidden": "An unexpected field was supplied.",
    "string_too_short": "The text is too short.",
    "string_too_long": "The text is too long.",
    "greater_than_equal": "The value is below the allowed range.",
    "less_than_equal": "The value is above the allowed range.",
    "uuid_parsing": "A valid UUID is required.",
}


def request_id(request: Request) -> UUID:
    existing = getattr(request.state, "request_id", None)
    if isinstance(existing, UUID):
        return existing
    try:
        identifier = UUID(request.headers.get("x-request-id", ""))
    except ValueError:
        identifier = uuid4()
    request.state.request_id = identifier
    return identifier


def validation_fields(errors: list[Any]) -> list[FieldError]:
    result = []
    for entry in errors[:20]:
        kind = entry.get("type", "")
        loc = entry.get("loc", ())
        if not isinstance(kind, str) or not re.fullmatch(r"[a-z_0-9]{1,80}", kind):
            kind = "invalid"
        # Extra-field names and values are caller data; never echo them.
        if kind == "extra_forbidden" or not all(
            isinstance(part, int)
            or (isinstance(part, str) and re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,40}", part))
            for part in loc[:8]
        ):
            field = "request"
        else:
            field = ".".join(str(part) for part in loc[:8])[:200]
        result.append(
            FieldError(
                field=field or "request",
                code=kind,
                message=FIELD_MESSAGES.get(kind, "The value is invalid."),
            )
        )
    return result


def error_response(
    request: Request,
    status: int,
    code: str | None = None,
    message: str | None = None,
    field_errors: list[FieldError] | None = None,
    retry_after: int | None = None,
    details: ConflictDetails | None = None,
) -> JSONResponse:
    standard_code, standard_message = PUBLIC_ERRORS.get(status, PUBLIC_ERRORS[500])
    identifier = request_id(request)
    data = ErrorEnvelope(
        error=ApiError(
            code=code or standard_code,
            message=message or standard_message,
            request_id=identifier,
            field_errors=field_errors,
            details=details,
        )
    )
    headers = {"Cache-Control": "private, no-store", "X-Request-ID": str(identifier)}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return JSONResponse(
        data.model_dump(mode="json", exclude_none=True), status_code=status, headers=headers
    )


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {
        status: {
            "model": ErrorEnvelope,
            "description": PUBLIC_ERRORS[status][1],
            "headers": {
                "X-Request-ID": {"schema": {"type": "string", "format": "uuid"}},
                **({"Retry-After": {"schema": {"type": "string"}}} if status in (429, 503) else {}),
                **({"WWW-Authenticate": {"schema": {"type": "string"}}} if status == 401 else {}),
            },
        }
        for status in statuses
    }
