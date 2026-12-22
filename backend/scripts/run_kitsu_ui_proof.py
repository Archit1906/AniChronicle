"""Opt-in disposable UI proof for the synthetic Kitsu candidate contract."""

import asyncio
import os

import httpx
import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.engine import make_url

from app.config import Settings, settings
from app.contracts.foundation import Capabilities
from app.main import app
from app.modules.catalogue.providers.registry import build_provider
from app.modules.core.candidate import get_candidate_provider


def mock_response(request: httpx.Request) -> httpx.Response:
    if request.url.params.get("filter[text]") == "Synthetic outage":
        return httpx.Response(429, headers={"Retry-After": "20"})
    segments = request.url.path.strip("/").split("/")
    kind = segments[2]
    key = "308" if kind == "anime" else "309"
    resource = {
        "id": key,
        "type": kind,
        "attributes": {
            "canonicalTitle": "Synthetic Kitsu Celestial " + kind.title(),
            "description": "Original fictional metadata for the isolated UI proof.",
            "subtype": "TV" if kind == "anime" else "manhwa",
            "status": "finished",
            "episodeCount": 12 if kind == "anime" else None,
            "chapterCount": 21 if kind == "manga" else None,
            "volumeCount": 4 if kind == "manga" else None,
            "averageRating": "82.25",
            "posterImage": {"original": "https://media.kitsu.io/synthetic/not-real.jpg"},
        },
    }
    data = resource if len(segments) == 4 else [resource]
    return httpx.Response(200, json={"data": data})


def main() -> None:
    config = settings()
    database = make_url(config.database_url or "postgresql://")
    if (
        os.getenv("ANI_RUN_KITSU_UI_PROOF") != "true"
        or config.app_env != "local"
        or config.dev_fixture_mode
        or config.metadata_provider != "none"
        or config.supabase_url != "http://127.0.0.1:54321"
        or database.host != "127.0.0.1"
        or database.port != 55435
        or database.database != "anichronicles"
        or database.username != "ani_app"
    ):
        raise RuntimeError("Only the isolated local Auth proof database is permitted")
    mock_config = Settings(
        app_env="test",
        metadata_provider="kitsu",
        dev_fixture_mode=True,
    )
    adapter = build_provider(mock_config, kitsu_transport=httpx.MockTransport(mock_response))
    app.dependency_overrides[get_candidate_provider] = lambda: adapter

    @app.middleware("http")
    async def synthetic_capabilities(request: Request, next_handler):
        if request.method == "GET" and request.url.path == "/v1/capabilities":
            return JSONResponse(
                Capabilities(
                    authentication=True,
                    catalogue=True,
                    automatic_discovery=True,
                    candidate_import=False,
                    library=True,
                    manual_tracking=True,
                    progress=True,
                ).model_dump()
            )
        return await next_handler(request)

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8304, access_log=False))
    asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    main()
