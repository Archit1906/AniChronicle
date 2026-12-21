from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.db.session import engine

VERSION = "0.1.0"
EXPECTED_SCHEMA = "0004_policies"
app = FastAPI(title="AniChronicles", version=VERSION)
# Validate configured safety rules immediately during application import.
settings()


@app.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "live"}


@app.get("/health/ready")
async def ready() -> JSONResponse:
    try:
        async with engine().connect() as conn:
            # Minimal metadata access through a public-schema-independent
            # restricted SECURITY DEFINER function, with no private data exposed.
            revision = await conn.scalar(text("SELECT ani.schema_revision()"))
            if revision != EXPECTED_SCHEMA:
                return JSONResponse({"status": "not_ready"}, status_code=503)
        return JSONResponse({"status": "ready"})
    except Exception:
        # Never send DB details or secrets to the client.
        return JSONResponse({"status": "not_ready"}, status_code=503)


@app.get("/v1/version")
async def version() -> dict[str, str]:
    return {"version": VERSION, "api": "v1"}


@app.get("/v1/capabilities")
async def capabilities() -> dict[str, bool]:
    return {
        "authentication": False,
        "catalogue": False,
        "manual_tracking": False,
        "library": False,
        "progress": False,
        "analytics": False,
        "offline_sync": False,
    }
