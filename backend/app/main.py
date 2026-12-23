import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException

from app.config import settings
from app.contracts.body_limit import ProfileBodyLimit
from app.contracts.common import CONTRACT_VERSION
from app.contracts.errors import error_response, error_responses, request_id, validation_fields
from app.contracts.foundation import Capabilities, LiveStatus, ReadyStatus, VersionInfo
from app.db.session import engine, runtime_role_is_restricted
from app.modules.auth.profiles import router as profile_router
from app.modules.auth.verification import BoundaryError
from app.modules.catalogue.providers.base import ProviderError
from app.modules.catalogue.providers.router import router as metadata_router
from app.modules.core.organization_router import router as organization_router
from app.modules.core.router import router as core_router
from app.modules.core.service import RevisionConflict

VERSION = "0.4.0"
EXPECTED_SCHEMA = "0007_library_organization"
app = FastAPI(title="AniChronicles", version=CONTRACT_VERSION)
# Validate configured safety rules immediately during application import.
settings()
if settings().app_env in ("local", "test"):
    app.include_router(metadata_router)
app.include_router(profile_router)
app.include_router(organization_router)
app.include_router(core_router)
app.add_middleware(ProfileBodyLimit)
LOGGER = logging.getLogger(__name__)


@app.middleware("http")
async def contract_headers(request: Request, call_next):
    identifier = request_id(request)
    try:
        response = await call_next(request)
    except Exception:
        # Do not log exception messages, URLs, body, tokens, SQL or traceback data.
        LOGGER.error("Unhandled API error request_id=%s", identifier)
        response = error_response(request, 500)
    response.headers["X-Request-ID"] = str(identifier)
    if request.url.path.startswith("/v1/") and request.url.path not in (
        "/v1/version",
        "/v1/capabilities",
    ):
        response.headers["Cache-Control"] = (
            "no-store" if request.url.path.startswith("/v1/dev/") else "private, no-store"
        )
    return response


@app.exception_handler(BoundaryError)
async def boundary_error(request: Request, exc: BoundaryError) -> JSONResponse:
    return error_response(
        request,
        exc.status,
        exc.code,
        exc.message,
        details=exc.details if isinstance(exc, RevisionConflict) else None,
    )


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    return error_response(request, 422, field_errors=validation_fields(list(exc.errors())))


@app.exception_handler(ProviderError)
async def provider_error(request: Request, exc: ProviderError) -> JSONResponse:
    return error_response(
        request, exc.status_code, exc.code, exc.public_message, retry_after=exc.retry_after
    )


@app.exception_handler(HTTPException)
async def safe_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    response = error_response(request, exc.status_code)
    if exc.status_code == 405 and exc.headers and "Allow" in exc.headers:
        response.headers["Allow"] = exc.headers["Allow"]
    return response


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    return error_response(request, 500)


@app.get("/health/live")
async def live() -> LiveStatus:
    return LiveStatus()


@app.get(
    "/health/ready",
    response_model=ReadyStatus,
    responses={
        503: {"model": ReadyStatus, "description": "Database unavailable or schema incompatible."}
    },
)
async def ready() -> ReadyStatus | JSONResponse:
    try:
        async with asyncio.timeout(5):
            async with engine().connect() as conn:
                # Verify the actual runtime role before reporting schema readiness.
                if await runtime_role_is_restricted(conn):
                    revision = await conn.scalar(text("SELECT ani.schema_revision()"))
                    if revision == EXPECTED_SCHEMA:
                        return ReadyStatus(status="ready")
    except Exception:
        pass
    return JSONResponse(ReadyStatus(status="not_ready").model_dump(), status_code=503)


@app.get("/v1/version")
async def version() -> VersionInfo:
    return VersionInfo(version=VERSION)


@app.get("/v1/capabilities", responses=error_responses(500))
async def capabilities() -> Capabilities:
    enabled = settings().auth_enabled
    return Capabilities(
        authentication=enabled,
        catalogue=enabled,
        manual_tracking=enabled,
        library=enabled,
        progress=enabled,
        collections=enabled,
        tags=enabled,
        franchises=enabled,
        manual_calendar=enabled,
    )
