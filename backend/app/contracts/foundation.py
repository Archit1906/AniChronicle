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
    contract_version: Literal["1.5.0"] = "1.5.0"


class Capabilities(Contract):
    authentication: bool
    catalogue: bool = False
    automatic_discovery: bool = False
    candidate_import: bool = False
    kitsu: Literal[False] = False
    manual_tracking: bool = False
    library: bool = False
    progress: bool = False
    analytics: Literal[False] = False
    offline_sync: Literal[False] = False
    myanimelist: Literal[False] = False
    collections: bool = False
    tags: bool = False
    franchises: bool = False
    manual_calendar: bool = False
    metadata_refresh: Literal[False] = False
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
        "/v1/catalog/search",
        "/v1/catalog/candidates",
        "/v1/catalog/candidates/{provider}/{source_type}/{source_id}",
        "/v1/catalog/titles/{title_id}",
        "/v1/catalog/manual",
        "/v1/catalog/manual/{title_id}",
        "/v1/catalog/titles/{title_id}/units",
        "/v1/catalog/titles/{title_id}/units/{unit_id}",
        "/v1/library",
        "/v1/library/{entry_id}",
        "/v1/library/{entry_id}/sessions",
        "/v1/sessions/{session_id}/progress",
        "/v1/sessions/{session_id}/progress/preview",
        "/v1/sessions/{session_id}/complete",
        "/v1/dashboard",
        "/v1/activity",
        "/v1/collections",
        "/v1/collections/{collection_id}",
        "/v1/collections/{collection_id}/items/{entry_id}",
        "/v1/tags",
        "/v1/tags/{tag_id}",
        "/v1/library/{entry_id}/tags/{tag_id}",
        "/v1/library/bulk",
        "/v1/franchises",
        "/v1/franchises/{franchise_id}",
        "/v1/franchises/{franchise_id}/relations",
        "/v1/franchises/{franchise_id}/relations/{relation_id}",
        "/v1/franchises/{franchise_id}/titles/{title_id}",
        "/v1/releases",
        "/v1/releases/{release_id}",
        "/v1/catalog/titles/{title_id}/refresh",
    }
)
