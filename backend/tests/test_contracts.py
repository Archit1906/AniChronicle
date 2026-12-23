"""Contract and draft compatibility checks with no unimplemented business routes."""

import hashlib
import json
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.contracts.common import ErrorEnvelope, Page, PageQuery
from app.contracts.draft import (
    LibraryPatch,
    ManualCreate,
    ProgressCommand,
    ProgressSummary,
    TitleSummary,
    Unit,
)
from app.contracts.draft_inventory import ENDPOINTS, examples, uid
from app.contracts.foundation import (
    FOUNDATION_PATHS,
    BootstrapRequest,
    Capabilities,
    LiveStatus,
    Profile,
    ReadyStatus,
    VersionInfo,
)
from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user
from scripts.export_contract import artifacts, draft_artifacts, foundation_schema, verify


def test_foundation_response_shapes_and_capabilities():
    with TestClient(app) as client:
        assert LiveStatus.model_validate(client.get("/health/live").json()).status == "live"
        version = VersionInfo.model_validate(client.get("/v1/version").json())
        assert version.version == "0.4.0" and version.api == "v1"
        assert version.contract_version == "1.5.0"
        flags = Capabilities.model_validate(client.get("/v1/capabilities").json())
        assert flags.myanimelist is False
        assert flags.automatic_discovery is False
        ready = client.get("/health/ready")
        status = ReadyStatus.model_validate(ready.json()).status
        assert (status, ready.status_code) in (("ready", 200), ("not_ready", 503))


def test_standard_errors_correlation_and_redaction():
    identifier = uid(300)
    with TestClient(app) as client:
        missing = client.get("/v1/me", headers={"X-Request-ID": identifier})
        assert missing.status_code == 401
        error = ErrorEnvelope.model_validate(missing.json()).error
        assert error.code == "UNAUTHENTICATED" and str(error.request_id) == identifier
        assert missing.headers["x-request-id"] == identifier
        assert "no-store" in missing.headers["cache-control"]
        invalid = client.get("/v1/dev/metadata/search?q=x&limit=101")
        assert invalid.status_code == 422
        assert ErrorEnvelope.model_validate(invalid.json()).error.field_errors
        owner = AuthenticatedUser(UUID(uid(1)), UUID(uid(2)))
        app.dependency_overrides[authenticated_user] = lambda: owner
        try:
            response = client.post(
                "/v1/me/bootstrap", json={"secret-synthetic-value": "private-input"}
            )
            assert response.status_code == 422
            envelope = ErrorEnvelope.model_validate(response.json())
            assert envelope.error.field_errors
            assert (
                "private-input" not in response.text
                and "secret-synthetic-value" not in response.text
            )
        finally:
            app.dependency_overrides.pop(authenticated_user, None)
        not_found = client.get("/v1/notifications")
        assert not_found.status_code == 404
        assert ErrorEnvelope.model_validate(not_found.json()).error.code == "NOT_FOUND"


def test_pagination_and_business_validation():
    assert PageQuery().limit == 20
    assert PageQuery(limit=100).limit == 100
    with pytest.raises(ValidationError):
        PageQuery(limit=101)
    with pytest.raises(ValidationError):
        Page[TitleSummary](items=[], next_cursor=None, has_more=True)
    with pytest.raises(ValidationError):
        BootstrapRequest.model_validate({"user_id": uid(1)})
    with pytest.raises(ValidationError):
        ManualCreate.model_validate(
            {"operation_id": uid(1), "display_title": "Test", "medium": "anime", "chapter_total": 1}
        )
    with pytest.raises(ValidationError):
        ManualCreate.model_validate(
            {"operation_id": uid(1), "display_title": "Test", "medium": "reading"}
        )
    with pytest.raises(ValidationError):
        LibraryPatch.model_validate({"operation_id": uid(1), "expected_revision": 0})
    with pytest.raises(ValidationError):
        LibraryPatch.model_validate({"operation_id": uid(1), "expected_revision": 1, "rating": 8.3})
    with pytest.raises(ValidationError):
        ProgressSummary.model_validate(
            {
                "unit_kind": "chapter",
                "completed_canonical": 1,
                "completed_extras": 0,
                "skipped": 0,
                "expected_total": None,
                "percentage": 100,
            }
        )
    with pytest.raises(ValidationError):
        ProgressCommand.model_validate(
            {"operation_id": uid(1), "expected_revision": 1, "action": "complete_unit"}
        )
    with pytest.raises(ValidationError):
        ProgressCommand.model_validate(
            {
                "operation_id": uid(1),
                "expected_revision": 1,
                "action": "complete_unit",
                "unit_id": uid(2),
                "time_precision": "instant",
            }
        )
    assert (
        Unit(
            unit_id=UUID(uid(2)),
            unit_kind="chapter",
            unit_key="12.5",
            display_label="12.5",
            order_key=12500,
        ).display_label
        == "12.5"
    )


def test_openapi_security_and_draft_separation():
    foundation = foundation_schema()
    runtime = app.openapi()
    assert set(foundation["paths"]) == FOUNDATION_PATHS
    assert foundation["components"]["securitySchemes"]["SupabaseBearer"]["scheme"] == "bearer"
    for path in ("/v1/me", "/v1/me/bootstrap"):
        operation = next(iter(foundation["paths"][path].values()))
        assert operation["security"] == [{"SupabaseBearer": []}]
        assert "401" in operation["responses"] and "503" in operation["responses"]
    draft, _ = draft_artifacts()
    assert draft["x-implementation-status"] == "draft"
    for endpoint in ENDPOINTS:
        if endpoint.method.lower() in runtime["paths"].get(endpoint.path, {}):
            assert endpoint.method.lower() not in draft["paths"].get(endpoint.path, {})
            continue
        operation = draft["paths"][endpoint.path][endpoint.method.lower()]
        assert operation["x-implementation-status"] == "draft"
    assert all(
        method not in runtime["paths"].get(path, {})
        for path, methods in draft["paths"].items()
        for method in methods
    )


def test_all_draft_examples_and_fixtures_roundtrip():
    samples, fixtures = examples()
    document, fixture_data = draft_artifacts()
    for endpoint in ENDPOINTS:
        if endpoint.method.lower() not in document["paths"].get(endpoint.path, {}):
            continue
        operation = document["paths"][endpoint.path][endpoint.method.lower()]
        for model in (endpoint.request, endpoint.response, endpoint.query):
            if model is not None:
                assert model.model_validate_json(samples[model].model_dump_json()) == samples[model]
        response = operation["responses"][str(endpoint.success_status)]["content"][
            "application/json"
        ]["example"]
        assert endpoint.response.model_validate(response) == samples[endpoint.response]
        if endpoint.request:
            request = operation["requestBody"]["content"]["application/json"]["example"]
            assert endpoint.request.model_validate(request) == samples[endpoint.request]
    for key, model in fixtures.items():
        assert type(model).model_validate(fixture_data[key]["value"]) == model
    assert fixtures["readingCatalogue"].items[0].chapter_total is None
    assert fixtures["emptyLibrary"].items == []


def test_artifacts_deterministic_and_pinned():
    first = artifacts()
    assert first == artifacts()
    manifest = json.loads(first["backend-version.json"])
    assert manifest["api_major_version"] == "v1"
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256(first[name]).hexdigest() == digest
    backend = Path(__file__).resolve().parents[1]
    verify(backend / "contracts", first)
    frontend = backend.parent / "frontend" / "contracts"
    if frontend.exists():
        verify(frontend, first)
    example = foundation_schema()["paths"]["/v1/me"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["example"]
    assert Profile.model_validate(example).created_at.utcoffset().total_seconds() == 0
