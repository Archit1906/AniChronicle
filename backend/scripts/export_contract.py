"""Deterministically export the implemented contract and separate draft inventory."""

import argparse
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from app.contracts.common import (
    API_MAJOR_VERSION,
    CONTRACT_VERSION,
    ApiError,
    ConflictDetails,
    ErrorEnvelope,
    FieldError,
)
from app.contracts.draft_inventory import ENDPOINTS, examples, uid
from app.contracts.errors import PUBLIC_ERRORS, error_responses
from app.contracts.foundation import (
    FOUNDATION_PATHS,
    BootstrapRequest,
    Capabilities,
    LiveStatus,
    Profile,
    ReadyStatus,
    VersionInfo,
)
from app.main import VERSION, app

BACKEND_REVISION = "refs/tags/api-contract-v1.2.0"
BASE = Path(__file__).resolve().parents[1]
OUTPUT = BASE / "contracts"


def canonical(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def dump(model: BaseModel) -> dict[str, Any]:
    # Every published example is validated by its Pydantic model again in JSON mode.
    return type(model).model_validate_json(model.model_dump_json()).model_dump(mode="json")


def error_example(status: int, code: str | None = None) -> dict[str, Any]:
    default_code, message = PUBLIC_ERRORS[status]
    details = None
    fields = None
    if status == 409 and code is None:
        default_code = "REVISION_CONFLICT"
        details = ConflictDetails(
            resource_type="library_entry",
            expected_revision=1,
            current_revision=2,
            retry_mode="review",
        )
    if status == 422:
        fields = [FieldError(field="body", code="invalid", message="The value is invalid.")]
    return dump(
        ErrorEnvelope(
            error=ApiError(
                code=code or default_code,
                message=message,
                request_id=UUID(uid(99)),
                field_errors=fields,
                details=details,
            )
        )
    )


def foundation_schema() -> dict[str, Any]:
    schema = deepcopy(app.openapi())
    schema["paths"] = {
        path: item for path, item in schema["paths"].items() if path in FOUNDATION_PATHS
    }
    if set(schema["paths"]) != FOUNDATION_PATHS:
        raise RuntimeError("Foundation route inventory does not match the application")
    # Keep the exact registered path operations and only their reachable component schemas.
    all_components = schema["components"]["schemas"]
    reachable = set(re.findall(r'#/components/schemas/([^"/]+)', json.dumps(schema["paths"])))
    pending = list(reachable)
    while pending:
        name = pending.pop()
        for dependency in re.findall(
            r'#/components/schemas/([^"/]+)', json.dumps(all_components[name])
        ):
            if dependency not in reachable:
                reachable.add(dependency)
                pending.append(dependency)
    schema["components"]["schemas"] = {name: all_components[name] for name in sorted(reachable)}
    schema["info"]["title"] = "AniChronicles foundation API"
    schema["info"]["description"] = (
        "Implemented foundation and core manual-tracking endpoints. "
        "Draft and local metadata proof are separate."
    )
    schema["x-api-major-version"] = API_MAJOR_VERSION
    schema["x-implementation-status"] = "implemented"
    samples, _ = examples()
    success = {
        "/health/live": LiveStatus(),
        "/health/ready": ReadyStatus(status="ready"),
        "/v1/version": VersionInfo(version=VERSION),
        "/v1/capabilities": Capabilities(authentication=False),
        "/v1/me": samples[Profile],
        "/v1/me/bootstrap": samples[Profile],
    }
    promoted = {(endpoint.path, endpoint.method.lower()): endpoint for endpoint in ENDPOINTS}
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            endpoint = promoted.get((path, method))
            for status, response in operation["responses"].items():
                response.setdefault("headers", {})["X-Request-ID"] = {
                    "schema": {"type": "string", "format": "uuid"}
                }
                if path.startswith("/v1/") and path not in ("/v1/version", "/v1/capabilities"):
                    response["headers"]["Cache-Control"] = {"schema": {"type": "string"}}
                if status in ("200", "201"):
                    response["content"]["application/json"]["example"] = dump(
                        samples[endpoint.response] if endpoint else success[path]
                    )
                elif path == "/health/ready" and status == "503":
                    response["content"]["application/json"]["example"] = dump(
                        ReadyStatus(status="not_ready")
                    )
                else:
                    response["content"]["application/json"]["example"] = error_example(
                        int(status),
                        "BOOTSTRAP_REQUIRED"
                        if status == "409"
                        and path in ("/v1/me", "/v1/me/bootstrap")
                        and method != "patch"
                        else None,
                    )
            if path == "/v1/me/bootstrap":
                operation["requestBody"]["content"]["application/json"]["example"] = dump(
                    BootstrapRequest()
                )
            elif endpoint and endpoint.request and "requestBody" in operation:
                operation["requestBody"]["content"]["application/json"]["example"] = dump(
                    samples[endpoint.request]
                )
    return schema


def draft_artifacts() -> tuple[dict[str, Any], dict[str, Any]]:
    samples, fixtures = examples()
    required = {
        model
        for endpoint in ENDPOINTS
        for model in (endpoint.request, endpoint.response, endpoint.query)
        if model is not None
    }
    if required - samples.keys():
        raise RuntimeError(f"Missing draft examples: {required - samples.keys()}")
    models = sorted(set(samples) | {ErrorEnvelope}, key=lambda model: model.__name__)
    refs, combined = models_json_schema(
        [(model, "validation") for model in models], ref_template="#/components/schemas/{model}"
    )
    components = combined["$defs"]

    def ref(model: type[BaseModel]) -> dict[str, Any]:
        return refs[(model, "validation")]

    for model, sample in samples.items():
        name = ref(model)["$ref"].split("/")[-1]
        components[name]["examples"] = [dump(sample)]

    paths: dict[str, Any] = {}
    implemented = app.openapi()["paths"]
    for endpoint in ENDPOINTS:
        if endpoint.method.lower() in implemented.get(endpoint.path, {}):
            continue
        item = paths.setdefault(endpoint.path, {})
        method = endpoint.method.lower()
        if method in item:
            raise RuntimeError("Duplicate draft endpoint")
        params = [
            {
                "name": name,
                "in": "path",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
            for name in re.findall(r"\{([a-z_]+)\}", endpoint.path)
        ]
        if endpoint.query:
            query_schema = components[ref(endpoint.query)["$ref"].split("/")[-1]]
            query_example = dump(samples[endpoint.query])
            params.extend(
                {
                    "name": name,
                    "in": "query",
                    "required": name in query_schema.get("required", []),
                    "schema": prop,
                    **(
                        {"example": query_example[name]}
                        if query_example.get(name) is not None
                        else {}
                    ),
                }
                for name, prop in query_schema.get("properties", {}).items()
            )
        operation: dict[str, Any] = {
            "operationId": method + "_" + re.sub(r"[^a-z0-9]+", "_", endpoint.path).strip("_"),
            "summary": f"Draft {endpoint.method} {endpoint.path}",
            "description": "Draft only. No operational route is implemented.",
            "x-implementation-status": "draft",
            "x-target-phase": endpoint.phase,
            "security": [{"SupabaseBearer": []}],
            "parameters": params,
            "responses": {
                str(endpoint.success_status): {
                    "description": "Proposed successful response",
                    "content": {
                        "application/json": {
                            "schema": ref(endpoint.response),
                            "example": dump(samples[endpoint.response]),
                        }
                    },
                },
                **{
                    str(status): {
                        "description": PUBLIC_ERRORS[status][1],
                        "headers": error_responses(status)[status]["headers"],
                        "content": {
                            "application/json": {
                                "schema": ref(ErrorEnvelope),
                                "example": error_example(status),
                            }
                        },
                    }
                    for status in (401, 403, 404, 409, 422, 429, 503)
                },
            },
        }
        if endpoint.request:
            operation["requestBody"] = {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": ref(endpoint.request),
                        "example": dump(samples[endpoint.request]),
                    }
                },
            }
        item[method] = operation
    document = {
        "openapi": "3.1.0",
        "info": {
            "title": "AniChronicles draft business contracts",
            "version": CONTRACT_VERSION,
            "description": "DRAFT ONLY. Operations are unavailable in backend and gateway.",
        },
        "x-api-major-version": API_MAJOR_VERSION,
        "x-implementation-status": "draft",
        "paths": paths,
        "components": {
            "schemas": components,
            "securitySchemes": {
                "SupabaseBearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
            },
        },
    }
    fixture_document = {
        name: {"schema": ref(type(value))["$ref"].split("/")[-1], "value": dump(value)}
        for name, value in fixtures.items()
    }
    return document, fixture_document


def artifacts() -> dict[str, bytes]:
    draft, fixtures = draft_artifacts()
    files = {
        "openapi.json": canonical(foundation_schema()),
        "draft-openapi.json": canonical(draft),
        "fixtures.json": canonical(fixtures),
    }
    manifest = {
        "api_major_version": API_MAJOR_VERSION,
        "contract_version": CONTRACT_VERSION,
        "backend_version": VERSION,
        "backend_revision": BACKEND_REVISION,
        "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    return files | {"backend-version.json": canonical(manifest)}


def verify(directory: Path, expected: dict[str, bytes]) -> None:
    stale = [
        name
        for name, data in expected.items()
        if not (directory / name).is_file() or (directory / name).read_bytes() != data
    ]
    if stale:
        raise RuntimeError(
            f"Contract artifacts are missing or stale in {directory}: {', '.join(stale)}"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--pin-frontend", type=Path)
    args = parser.parse_args()
    expected = artifacts()
    if args.check:
        verify(OUTPUT, expected)
        if args.pin_frontend:
            verify(args.pin_frontend, expected)
    else:
        for target in (OUTPUT, args.pin_frontend):
            if target is not None:
                target.mkdir(parents=True, exist_ok=True)
                for name, data in expected.items():
                    (target / name).write_bytes(data)
    print("Contract artifacts verified" if args.check else "Contract artifacts exported")


if __name__ == "__main__":
    main()
