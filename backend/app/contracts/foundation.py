"""Wire models for the six implemented foundation endpoints."""

from typing import Any, Literal
from uuid import UUID

from .common import Contract, Revision, UtcTimestamp


class LiveStatus(Contract):
    status: Literal["live"] = "live"


class ReadyStatus(Contract):
    status: Literal["ready", "not_ready"]


class VersionInfo(Contract):
    version: str
    api: Literal["v1"] = "v1"
    contract_version: Literal["1.0.0"] = "1.0.0"


class Capabilities(Contract):
    authentication: bool
    catalogue: Literal[False] = False
    manual_tracking: Literal[False] = False
    library: Literal[False] = False
    progress: Literal[False] = False
    analytics: Literal[False] = False
    offline_sync: Literal[False] = False
    myanimelist: Literal[False] = False
    collections: Literal[False] = False
    recommendations: Literal[False] = False
    reminders: Literal[False] = False
    ai: Literal[False] = False
    tier_lists: Literal[False] = False


class Profile(Contract):
    user_id: UUID
    display_name: str
    avatar_url: str | None
    time_zone: str
    theme: Literal["system", "light", "dark"]
    preferences: dict[str, Any]
    account_state: Literal["active", "deletion_pending"]
    revision: Revision
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class BootstrapRequest(Contract):
    """Empty command. The verified subject determines ownership."""


FOUNDATION_PATHS = frozenset(
    {
        "/health/live",
        "/health/ready",
        "/v1/version",
        "/v1/capabilities",
        "/v1/me",
        "/v1/me/bootstrap",
    }
)
