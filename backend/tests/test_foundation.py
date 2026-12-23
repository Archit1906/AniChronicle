import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.db.models import metadata
from app.main import app


def test_health_and_capabilities():
    with TestClient(app) as client:
        assert client.get("/health/live").json() == {"status": "live"}
        assert client.get("/v1/version").json()["version"] == "0.4.0"
        assert not any(client.get("/v1/capabilities").json().values())
        assert client.get("/v1/library").status_code == 401


@pytest.mark.parametrize("env", ["preview", "production"])
def test_deployment_blocked_until_verified_auth(env):
    with pytest.raises(ValidationError):
        Settings(app_env=env, database_url="postgresql+psycopg://example")


def test_fixture_explicit():
    with pytest.raises(ValidationError):
        Settings(app_env="local", metadata_provider="fixture", dev_fixture_mode=False)


def test_all_core_tables_mapped():
    assert set(metadata.tables) == {
        f"ani.{name}"
        for name in (
            "profiles",
            "media_titles",
            "external_identifiers",
            "media_units",
            "genres",
            "media_genres",
            "media_relations",
            "library_entries",
            "tracking_sessions",
            "sync_operations",
            "progress_events",
            "unit_progress",
            "collections",
            "collection_items",
            "tags",
            "entry_tags",
            "franchises",
            "franchise_titles",
            "release_events",
        )
    }
