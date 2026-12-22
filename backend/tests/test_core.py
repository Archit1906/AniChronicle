import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import session
from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user

pytestmark = pytest.mark.postgres


@pytest.mark.asyncio
async def test_persistent_core_account_boundaries(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("PostgreSQL trial database required")
    engine = create_async_engine(url)
    monkeypatch.setattr(session, "engine", lambda: engine)
    owner, other = uuid4(), uuid4()
    subject = owner
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(subject, uuid4())

    def op():
        return {"operation_id": str(uuid4())}

    async def request(client, method, path, status=200, **kwargs):
        response = await client.request(method, "/v1" + path, **kwargs)
        assert response.status_code == status, (path, response.status_code, response.text)
        return response.json()

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            await request(client, "POST", "/me/bootstrap")
            unavailable = await request(
                client,
                "POST",
                "/library",
                503,
                json={
                    **op(),
                    "candidate": {
                        "provider": "kitsu",
                        "source_type": "manga",
                        "source_id": "42",
                        "attribution": "Synthetic Kitsu candidate",
                    },
                },
            )
            assert unavailable["error"]["code"] == "PROVIDER_DISABLED"
            assert (await request(client, "GET", "/library"))["items"] == []
            initial = {
                **op(),
                "display_title": "Synthetic Phase Five",
                "aliases": ["Synthetic Alias"],
                "medium": "anime",
                "episode_total": 3,
                "add_to_library": True,
                "initial_status": "active",
            }
            created = await request(client, "POST", "/catalog/manual", 201, json=initial)
            assert await request(client, "POST", "/catalog/manual", 201, json=initial) == created
            await request(
                client, "POST", "/catalog/manual", 409, json={**initial, "display_title": "changed"}
            )
            title = created["title"]["title_id"]
            entry = created["library_entry"]["entry_id"]
            assert (await request(client, "GET", "/catalog/search?query=Synthetic%20Alias"))[
                "items"
            ][0]["title_id"] == title
            assert (await request(client, "GET", "/library"))["items"][0]["entry_id"] == entry
            sessions = await request(client, "GET", f"/library/{entry}/sessions")
            current = sessions["items"][0]
            sid = current["session_id"]
            path = f"/sessions/{sid}/progress"
            units = (await request(client, "GET", path))["items"]
            body = {
                **op(),
                "expected_revision": current["revision"],
                "action": "complete_unit",
                "unit_id": units[1]["unit_id"],
            }
            first, second = await asyncio.gather(
                request(client, "POST", path, json=body), request(client, "POST", path, json=body)
            )
            assert first == second
            after = await request(client, "GET", path)
            assert after["items"][1]["state"] == "completed"
            assert after["session"]["progress"]["resume_unit"]["display_label"] == "1"
            await request(client, "POST", path, 409, json={**body, **op()})
            history = (await request(client, "GET", "/activity"))["items"]
            assert len(history) == 1
            await request(
                client,
                "POST",
                path,
                json={
                    **op(),
                    "expected_revision": after["session"]["revision"],
                    "action": "undo_event",
                    "event_id": history[0]["event_id"],
                },
            )
            assert (await request(client, "GET", path))["items"][1]["state"] == "unlogged"
            row = await request(client, "GET", f"/library/{entry}")
            await request(
                client,
                "PATCH",
                f"/library/{entry}",
                json={
                    **op(),
                    "expected_revision": row["revision"],
                    "rating": 8.5,
                    "private_notes": "synthetic note",
                },
            )
            subject = other
            await request(client, "POST", "/me/bootstrap")
            assert (await request(client, "GET", "/library"))["items"] == []
            await request(client, "GET", f"/catalog/titles/{title}", 404)
            await request(client, "GET", f"/library/{entry}", 404)
            await request(client, "GET", path, 404)
            await request(client, "POST", path, 404, json={**body, **op()})
            subject = owner
            row = await request(client, "GET", f"/library/{entry}")
            assert row["rating"] == 8.5 and row["private_notes"] == "synthetic note"
            await request(
                client,
                "DELETE",
                f"/library/{entry}",
                params={**op(), "expected_revision": row["revision"], "confirm": True},
            )
            assert (await request(client, "GET", "/library"))["items"] == []
            assert len((await request(client, "GET", "/activity"))["items"]) == 2
            reading = await request(
                client,
                "POST",
                "/catalog/manual",
                201,
                json={
                    **op(),
                    "display_title": "Synthetic Reading",
                    "medium": "reading",
                    "reading_type": "manhwa",
                    "volume_total": 2,
                    "add_to_library": True,
                    "initial_status": "active",
                },
            )
            entry_id = reading["library_entry"]["entry_id"]
            sid = (await request(client, "GET", f"/library/{entry_id}/sessions"))["items"][0][
                "session_id"
            ]
            path = f"/sessions/{sid}/progress"
            current = (await request(client, "GET", path))["session"]
            chapter = {
                **op(),
                "expected_revision": current["revision"],
                "action": "complete_label",
                "unit_kind": "chapter",
                "unit_label": "12.5",
                "time_precision": "unknown",
            }
            logged = await request(client, "POST", path, json=chapter)
            assert logged["progress"]["percentage"] is None
            assert logged["progress"]["completed_canonical"] == 1
            duplicate = await request(
                client,
                "POST",
                path,
                json={**chapter, **op(), "expected_revision": logged["revision"]},
            )
            assert duplicate["outcome"] == "no_change"
            await request(
                client,
                "POST",
                path,
                422,
                json={
                    **op(),
                    "expected_revision": logged["revision"],
                    "action": "complete_label",
                    "unit_kind": "volume",
                    "unit_label": "3",
                },
            )
            volume = next(
                u
                for u in (await request(client, "GET", path))["items"]
                if u["unit_kind"] == "volume"
            )
            logged = await request(
                client,
                "POST",
                path,
                json={
                    **op(),
                    "expected_revision": logged["revision"],
                    "action": "complete_unit",
                    "unit_id": volume["unit_id"],
                },
            )
            row = await request(client, "GET", f"/library/{entry_id}")
            assert (
                row["volume_progress"]["completed_canonical"] == 1
                and row["progress"]["completed_canonical"] == 1
            )
            done = await request(
                client,
                "POST",
                f"/sessions/{sid}/complete",
                json={**op(), "expected_revision": logged["revision"]},
            )
            assert done["status"] == "completed"
            row = await request(client, "GET", f"/library/{entry_id}")
            repeated = await request(
                client,
                "POST",
                f"/library/{entry_id}/sessions",
                201,
                json={**op(), "expected_revision": row["revision"], "mode": "repeat"},
            )
            assert (
                repeated["session_number"] == 2 and repeated["progress"]["completed_canonical"] == 0
            )
            assert (
                len((await request(client, "GET", f"/library/{entry_id}/sessions"))["items"]) == 2
            )
            past = await request(
                client,
                "POST",
                "/catalog/manual",
                201,
                json={
                    **op(),
                    "display_title": "Historical title",
                    "medium": "anime",
                    "add_to_library": True,
                    "initial_status": "completed",
                },
            )
            past_id = past["library_entry"]["entry_id"]
            historical = (await request(client, "GET", f"/library/{past_id}/sessions"))["items"][0]
            assert historical["status"] == "completed" and historical["completed_at"] is None
    finally:
        app.dependency_overrides.pop(authenticated_user, None)
        await engine.dispose()
