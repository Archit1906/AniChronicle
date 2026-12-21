"""The authenticated profile foundation: read and idempotent bootstrap only."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.db.models import profiles
from app.db.session import owned_transaction

from .verification import BoundaryError, User

router = APIRouter(prefix="/v1/me", tags=["Authenticated profile"])


class Profile(BaseModel):
    user_id: UUID
    display_name: str
    avatar_url: str | None
    time_zone: str
    theme: Literal["system", "light", "dark"]
    preferences: dict[str, Any]
    account_state: Literal["active", "deletion_pending"]
    revision: int
    created_at: datetime
    updated_at: datetime


class BootstrapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


async def profile(user: User, bootstrap: bool) -> Profile:
    try:
        async with owned_transaction(user.subject) as db:
            if bootstrap:
                await db.execute(
                    insert(profiles)
                    .values(user_id=user.subject, display_name="AniChronicles member")
                    .on_conflict_do_nothing(index_elements=[profiles.c.user_id])
                )
            result = await db.execute(select(profiles).where(profiles.c.user_id == user.subject))
            row = result.mappings().one_or_none()
            if row is None:
                raise BoundaryError(409, "BOOTSTRAP_REQUIRED", "Create your profile to continue.")
            if row["account_state"] != "active":
                raise BoundaryError(403, "ACCOUNT_UNAVAILABLE", "This account is unavailable.")
            return Profile.model_validate(dict(row))
    except (SQLAlchemyError, RuntimeError):
        raise BoundaryError(503, "PROFILE_UNAVAILABLE", "Profile service is unavailable.") from None


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


@router.get("", response_model=Profile)
async def read_me(user: User, response: Response) -> Profile:
    private_response(response)
    return await profile(user, False)


@router.post("/bootstrap", response_model=Profile)
async def bootstrap_me(
    user: User, response: Response, request: Request, command: BootstrapRequest | None = None
) -> Profile:
    if request.query_params:
        raise BoundaryError(422, "INVALID_REQUEST", "Profile bootstrap takes no query parameters.")
    private_response(response)
    return await profile(user, True)
