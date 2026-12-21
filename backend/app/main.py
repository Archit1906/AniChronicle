from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException

from app.config import settings
from app.contracts.common import CONTRACT_VERSION
from app.contracts.errors import error_response, error_responses, request_id, validation_fields
from app.contracts.foundation import Capabilities, LiveStatus, ReadyStatus, VersionInfo
from app.db.session import engine
from app.modules.auth.profiles import router as profile_router
from app.modules.auth.verification import BoundaryError
from app.modules.catalogue.providers.base import ProviderError
from app.modules.catalogue.providers.router import router as metadata_router

VERSION = "0.1.0"
EXPECTED_SCHEMA = "0004_policies"
app = FastAPI(title="AniChronicles", version=CONTRACT_VERSION)
# Validate configured safety rules immediately during application import.
settings()
if settings().app_env in ("local", "test"):
    app.include_router(metadata_router)
app.include_router(profile_router)


@app.middleware("http")
async def contract_headers(request: Request, call_next):
    identifier = request_id(request)
    response = await call_next(request)
    response.headers["X-Request-ID"] = str(identifier)
    if request.url.path == "/v1/me" or request.url.path.startswith("/v1/me/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(BoundaryError)
async def boundary_error(request: Request, exc: BoundaryError) -> JSONResponse:
    return error_response(request, exc.status, exc.code, exc.message)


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
        async with engine().connect() as conn:
            # Only minimal schema compatibility information is exposed.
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
    return Capabilities(authentication=settings().auth_enabled)
