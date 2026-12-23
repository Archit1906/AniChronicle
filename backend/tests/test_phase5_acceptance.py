"""Phase 5 acceptance regressions against isolated PostgreSQL."""

import asyncio
import os
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import session
from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user

pytestmark = pytest.mark.postgres


def operation():
    return {"operation_id": str(uuid4())}


async def call(client, method, path, status=200, **kwargs):
    response = await client.request(method, "/v1" + path, **kwargs)
    assert response.status_code == status, (method, path, response.status_code, response.text)
    return response.json()


@pytest_asyncio.fixture
async def account_client(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Isolated PostgreSQL required")
    engine = create_async_engine(url)
    monkeypatch.setattr(session, "engine", lambda: engine)
    owner = uuid4()
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(owner, uuid4())
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            await call(client, "POST", "/me/bootstrap")
            yield client, owner, engine
    finally:
        app.dependency_overrides.pop(authenticated_user, None)
        await engine.dispose()


async def create(client, **fields):
    defaults = {
        "display_title": "Synthetic Acceptance",
        "medium": "anime",
        "add_to_library": True,
        "initial_status": "active",
    }
    return await call(
        client, "POST", "/catalog/manual", 201, json={**operation(), **defaults, **fields}
    )


async def current(client, entry_id):
    passes = (await call(client, "GET", f"/library/{entry_id}/sessions"))["items"]
    return passes[-1]


async def progress(client, sid):
    return await call(client, "GET", f"/sessions/{sid}/progress")


async def log(client, sid, revision, action, **fields):
    return await call(
        client,
        "POST",
        f"/sessions/{sid}/progress",
        json={
            **operation(),
            "expected_revision": revision,
            "action": action,
            **fields,
        },
    )


@pytest.mark.asyncio
async def test_catalogue_library_profile_and_dashboard(account_client):
    client, _, _ = account_client
    # Five supported kinds, similarly named independent titles and private title-only creation.
    created = []
    for media in ("anime", "manga", "manhwa", "manhua", "unclassified"):
        fields = (
            {"medium": "anime"}
            if media == "anime"
            else {"medium": "reading", "reading_type": media}
        )
        created.append(
            await create(client, **fields, aliases=[f"Alias {media}"], add_to_library=False)
        )
    assert len({item["title"]["title_id"] for item in created}) == 5
    page = await call(client, "GET", "/catalog/search?query=Alias&limit=2")
    assert len(page["items"]) == 2 and page["has_more"]
    next_page = await call(
        client,
        "GET",
        "/catalog/search",
        params={"query": "Alias", "limit": 2, "cursor": page["next_cursor"]},
    )
    assert not {item["title_id"] for item in page["items"]} & {
        item["title_id"] for item in next_page["items"]
    }
    assert (
        await call(client, "GET", "/catalog/search?query=Alias&medium=reading&reading_type=manhua")
    )["items"][0]["reading_type"] == "manhua"
    assert (await call(client, "GET", "/library"))["items"] == []
    states = ("active", "active", "planned", "dropped", "completed")
    entries = []
    for result, status in zip(created, states, strict=True):
        command = {**operation(), "title_id": result["title"]["title_id"], "status": status}
        added = await call(client, "POST", "/library", 201, json=command)
        entries.append(added["entry"])
        assert await call(client, "POST", "/library", 201, json=command) == added
        duplicate = await call(client, "POST", "/library", 201, json={**command, **operation()})
        assert duplicate["receipt"]["outcome"] == "no_change"
        assert duplicate["entry"]["entry_id"] == added["entry"]["entry_id"]
    dash = await call(client, "GET", "/dashboard")
    assert (
        dash["watching"],
        dash["reading"],
        dash["planned"],
        dash["dropped"],
        dash["completed"],
        dash["completed_sessions"],
    ) == (1, 1, 1, 1, 1, 1)
    assert len(dash["continue_items"]) == 2
    assert len((await call(client, "GET", "/library?medium=reading&status=active"))["items"]) == 1
    assert len((await call(client, "GET", "/library?query=Alias%20Manga"))["items"]) == 1
    entry = entries[0]
    path = f"/library/{entry['entry_id']}"
    edit = {
        **operation(),
        "expected_revision": entry["revision"],
        "rating": 0,
        "private_notes": "Synthetic notes",
        "started_on": "2024-01-01",
        "favorite": True,
    }
    saved = (await call(client, "PATCH", path, json=edit))["entry"]
    assert (
        saved["rating"] == 0 and saved["favorite"] and saved["private_notes"] == "Synthetic notes"
    )
    assert (await call(client, "GET", "/library?sort=rating"))["items"][0]["entry_id"] == entry[
        "entry_id"
    ]
    await call(
        client,
        "PATCH",
        path,
        409,
        json={**operation(), "expected_revision": entry["revision"], "rating": 8.5},
    )
    await call(
        client,
        "PATCH",
        path,
        409,
        json={**operation(), "expected_revision": entry["revision"], "status": "completed"},
    )
    assert (await call(client, "GET", path))["rating"] == 0
    saved = (
        await call(
            client,
            "PATCH",
            path,
            json={
                **operation(),
                "expected_revision": saved["revision"],
                "rating": None,
                "status": "on_hold",
            },
        )
    )["entry"]
    assert saved["rating"] is None
    assert (await current(client, entry["entry_id"]))["status"] == "paused"
    saved = (
        await call(
            client,
            "PATCH",
            path,
            json={**operation(), "expected_revision": saved["revision"], "status": "dropped"},
        )
    )["entry"]
    assert (await current(client, entry["entry_id"]))["status"] == "abandoned"
    saved = (
        await call(
            client,
            "PATCH",
            path,
            json={**operation(), "expected_revision": saved["revision"], "status": "completed"},
        )
    )["entry"]
    assert (await current(client, entry["entry_id"]))["status"] == "completed"
    removal = {**operation(), "expected_revision": saved["revision"]}
    await call(client, "DELETE", path, 422, params={**removal, "confirm": False})
    assert (await call(client, "GET", path))["entry_id"] == entry["entry_id"]
    removed = await call(client, "DELETE", path, params={**removal, "confirm": True})
    assert await call(client, "DELETE", path, params={**removal, "confirm": True}) == removed
    await call(client, "GET", path, 404)
    assert (await call(client, "GET", "/dashboard"))["completed_sessions"] == 2
    restored = (
        await call(
            client,
            "POST",
            "/library",
            201,
            json={**operation(), "title_id": entry["title"]["title_id"]},
        )
    )["entry"]
    assert (
        restored["entry_id"] == entry["entry_id"] and restored["private_notes"] == "Synthetic notes"
    )
    profile = await call(client, "GET", "/me")
    command = {
        **operation(),
        "expected_revision": profile["revision"],
        "display_name": "Synthetic Reader",
        "theme": "dark",
        "time_zone": "Asia/Kolkata",
        "preferred_media": ["manga", "manhwa"],
        "favorite_genres": ["Adventure"],
        "reduced_motion": "reduce",
    }
    updated = await call(client, "PATCH", "/me", json=command)
    assert updated["preferences"]["preferred_media"] == ["manga", "manhwa"]
    assert updated["preferences"]["favorite_genres"] == ["Adventure"]
    assert updated["theme"] == "dark" and updated["time_zone"] == "Asia/Kolkata"
    assert await call(client, "PATCH", "/me", json=command) == updated
    await call(
        client,
        "PATCH",
        "/me",
        409,
        json={**operation(), "expected_revision": profile["revision"], "theme": "light"},
    )


@pytest.mark.asyncio
async def test_unknown_to_known_totals_extra_units_and_resume(account_client):
    client, _, _ = account_client
    reading = await create(client, medium="reading", reading_type="manhwa")
    eid = reading["library_entry"]["entry_id"]
    tid = reading["title"]["title_id"]
    sid = (await current(client, eid))["session_id"]
    rev = (await progress(client, sid))["session"]["revision"]
    first = await log(client, sid, rev, "complete_label", unit_kind="chapter", unit_label="12.50")
    assert first["progress"]["percentage"] is None
    dupe = await log(
        client, sid, first["revision"], "complete_label", unit_kind="chapter", unit_label="012.5"
    )
    assert dupe["outcome"] == "no_change"
    zero = await log(
        client, sid, dupe["revision"], "complete_label", unit_kind="chapter", unit_label="000"
    )
    assert zero["progress"]["completed_canonical"] == 2
    old = (await progress(client, sid))["items"]
    old_ids = {unit["unit_id"] for unit in old}
    updated = await call(
        client,
        "PATCH",
        f"/catalog/manual/{tid}",
        json={**operation(), "expected_revision": reading["title"]["revision"], "chapter_total": 2},
    )
    assert updated["library_entry"]["progress"]["metadata_mismatch"]
    assert updated["library_entry"]["progress"]["percentage"] is None
    assert updated["library_entry"]["progress"]["resume_unit"]["display_label"] == "1"
    state = await progress(client, sid)
    assert old_ids <= {unit["unit_id"] for unit in state["items"]}
    rev = state["session"]["revision"]
    for unit in state["items"]:
        if unit["unit_id"] in old_ids:
            result = await log(client, sid, rev, "clear_unit", unit_id=unit["unit_id"])
            rev = result["revision"]
    assert (
        not result["progress"]["metadata_mismatch"]
        and result["progress"]["completed_canonical"] == 0
    )
    extra = await log(
        client,
        sid,
        rev,
        "complete_label",
        unit_kind="chapter",
        unit_label="Special A",
        is_extra=True,
    )
    assert extra["progress"]["completed_extras"] == 1 and extra["progress"]["percentage"] == 0
    state = await progress(client, sid)
    canonical = {
        unit["display_label"]: unit["unit_id"]
        for unit in state["items"]
        if unit["display_label"] in ("1", "2")
    }
    first = await log(client, sid, extra["revision"], "complete_unit", unit_id=canonical["1"])
    all_done = await log(client, sid, first["revision"], "complete_through", unit_id=canonical["2"])
    assert (
        all_done["progress"]["percentage"] == 100 and all_done["progress"]["completion_suggested"]
    )
    assert all_done["progress"]["completed_extras"] == 1
    result = await log(client, sid, all_done["revision"], "clear_unit", unit_id=canonical["1"])
    changed = await call(
        client,
        "PATCH",
        f"/catalog/manual/{tid}",
        json={**operation(), "expected_revision": updated["title"]["revision"], "chapter_total": 1},
    )
    assert changed["library_entry"]["progress"]["metadata_mismatch"]
    assert changed["library_entry"]["progress"]["percentage"] is None
    assert changed["library_entry"]["progress"]["resume_unit"]["display_label"] == "1"
    assert not changed["library_entry"]["progress"]["completion_suggested"]


@pytest.mark.asyncio
async def test_atomic_rollback_and_concurrent_revision_conflict(account_client):
    client, _, _ = account_client
    anime = await create(client, episode_total=3)
    eid = anime["library_entry"]["entry_id"]
    tid = anime["title"]["title_id"]
    sid = (await current(client, eid))["session_id"]
    state = await progress(client, sid)
    rev = state["session"]["revision"]
    ids = {unit["display_label"]: unit["unit_id"] for unit in state["items"]}
    one = {**operation(), "expected_revision": rev, "action": "complete_unit", "unit_id": ids["1"]}
    two = {**operation(), "expected_revision": rev, "action": "complete_unit", "unit_id": ids["2"]}
    responses = await asyncio.gather(
        client.post(f"/v1/sessions/{sid}/progress", json=one),
        client.post(f"/v1/sessions/{sid}/progress", json=two),
    )
    assert sorted(response.status_code for response in responses) == [200, 409]
    result = next(response.json() for response in responses if response.status_code == 200)
    winner = one if responses[0].status_code == 200 else two
    assert await call(client, "POST", f"/sessions/{sid}/progress", json=winner) == result
    await call(
        client, "POST", f"/sessions/{sid}/progress", 409, json={**winner, "unit_id": ids["3"]}
    )
    await call(
        client,
        "PATCH",
        f"/catalog/manual/{tid}",
        json={**operation(), "expected_revision": anime["title"]["revision"], "episode_total": 2},
    )
    state = await progress(client, sid)
    unlogged = next(
        unit["unit_id"]
        for unit in state["items"]
        if unit["display_label"] in ("1", "2") and unit["state"] == "unlogged"
    )
    history = (await call(client, "GET", "/activity"))["items"]
    entry = await call(client, "GET", f"/library/{eid}")
    # The first unit would mutate, the second is now outside the declared total.
    failed = {
        **operation(),
        "expected_revision": state["session"]["revision"],
        "action": "complete_units",
        "unit_ids": [unlogged, ids["3"]],
    }
    await call(client, "POST", f"/sessions/{sid}/progress", 422, json=failed)
    assert await progress(client, sid) == state
    assert (await call(client, "GET", "/activity"))["items"] == history
    assert (await call(client, "GET", f"/library/{eid}"))["revision"] == entry["revision"]
    # A rolled-back command left no receipt.
    replay = await call(
        client, "POST", f"/sessions/{sid}/progress", json={**failed, "unit_ids": [unlogged]}
    )
    assert replay["progress"]["percentage"] == 100


@pytest.mark.asyncio
async def test_undo_repeated_correction_retains_original_completion(account_client):
    client, owner, engine = account_client
    anime = await create(client, episode_total=2)
    sid = (await current(client, anime["library_entry"]["entry_id"]))["session_id"]
    state = await progress(client, sid)
    unit = state["items"][0]["unit_id"]
    complete = await log(
        client,
        sid,
        state["session"]["revision"],
        "complete_unit",
        unit_id=unit,
        time_precision="date",
        occurred_on="2024-01-02",
    )
    original = (await call(client, "GET", "/activity"))["items"][0]
    assert original["undo_eligible"] and original["occurred_on"] == "2024-01-02"
    rev = complete["revision"]
    for _ in range(2):
        cleared = await log(client, sid, rev, "clear_unit", unit_id=unit)
        events = (await call(client, "GET", "/activity"))["items"]
        latest = events[0]
        assert latest["undo_eligible"] and latest["unit_id"] == unit
        assert not next(event for event in events if event["event_id"] == original["event_id"])[
            "undo_eligible"
        ]
        await call(
            client,
            "POST",
            f"/sessions/{sid}/progress",
            409,
            json={
                **operation(),
                "expected_revision": cleared["revision"],
                "action": "undo_event",
                "event_id": original["event_id"],
            },
        )
        command = {
            **operation(),
            "expected_revision": cleared["revision"],
            "action": "undo_event",
            "event_id": latest["event_id"],
        }
        reversal = await call(client, "POST", f"/sessions/{sid}/progress", json=command)
        assert await call(client, "POST", f"/sessions/{sid}/progress", json=command) == reversal
        rev = reversal["revision"]
        assert reversal["progress"]["completed_canonical"] == 1
    async with session.owned_transaction(owner, engine) as db:
        effective = await db.scalar(
            text(
                "SELECT completion_event_id FROM ani.unit_progress "
                "WHERE session_id=:sid AND unit_id=:uid"
            ),
            {"sid": sid, "uid": unit},
        )
        assert str(effective) == original["event_id"]


@pytest.mark.asyncio
async def test_long_known_range_only_counts_new_units(account_client):
    client, _, _ = account_client
    anime = await create(client, episode_total=150)
    sid = (await current(client, anime["library_entry"]["entry_id"]))["session_id"]
    first_page = await call(client, "GET", f"/sessions/{sid}/progress", params={"limit": 100})
    last_page = await call(
        client,
        "GET",
        f"/sessions/{sid}/progress",
        params={"limit": 100, "cursor": first_page["next_cursor"]},
    )
    result = await log(
        client,
        sid,
        first_page["session"]["revision"],
        "complete_through",
        unit_id=first_page["items"][-1]["unit_id"],
    )
    assert result["progress"]["completed_canonical"] == 100
    result = await log(
        client,
        sid,
        result["revision"],
        "complete_through",
        unit_id=last_page["items"][-1]["unit_id"],
    )
    assert (
        result["progress"]["completed_canonical"] == 150 and result["progress"]["percentage"] == 100
    )
