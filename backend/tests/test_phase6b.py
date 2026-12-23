"""Real PostgreSQL acceptance for Phase 6B, using synthetic isolated accounts."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import create_async_engine
from test_phase5_acceptance import account_client as account_client
from test_phase5_acceptance import call, create, current, log, operation, progress

from app.db.models import media_titles
from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]


async def entry(client, id):
    return await call(client, "GET", f"/library/{id}")


async def bulk(client, ids, action, **fields):
    rows = [await entry(client, id) for id in ids]
    payload = {
        **operation(),
        "entries": [
            {"entry_id": row["entry_id"], "expected_revision": row["revision"]} for row in rows
        ],
        "action": action,
        **fields,
    }
    result = await call(client, "POST", "/library/bulk", json=payload)
    assert await call(client, "POST", "/library/bulk", json=payload) == result
    return result


async def test_collections_favorites_and_delete_preserves_history(account_client):
    client, _, _ = account_client
    anime = await create(client, episode_total=2)
    reading = await create(client, medium="reading", reading_type="manga", chapter_total=2)
    a = anime["library_entry"]["entry_id"]
    b = reading["library_entry"]["entry_id"]
    sid = (await current(client, a))["session_id"]
    first = (await progress(client, sid))["items"][0]
    await log(
        client,
        sid,
        (await current(client, a))["revision"],
        "complete_unit",
        unit_id=first["unit_id"],
    )
    assert (await bulk(client, [a, b], "favorite", favorite=True))["affected"] == 2
    assert (await bulk(client, [a, b], "favorite", favorite=True))["unchanged"] == 2
    assert len((await call(client, "GET", "/library?favorite=true"))["items"]) == 2
    c = await call(
        client,
        "POST",
        "/collections",
        201,
        json={**operation(), "name": " Weekend List ", "description": "Synthetic mixed collection"},
    )
    cid = c["collection_id"]
    await call(client, "POST", "/collections", 409, json={**operation(), "name": "weekend list"})
    added = await bulk(
        client, [a, b], "add_collection", target_id=cid, target_revision=c["revision"]
    )
    assert added["affected"] == 2
    c = await call(client, "GET", f"/collections/{cid}")
    assert set(c["entry_ids"]) == {a, b}
    assert (
        await bulk(client, [a], "add_collection", target_id=cid, target_revision=c["revision"])
    )["unchanged"] == 1
    assert len((await call(client, "GET", f"/library?collection_id={cid}"))["items"]) == 2
    c = await call(
        client,
        "PATCH",
        f"/collections/{cid}",
        json={
            **operation(),
            "expected_revision": c["revision"],
            "name": "Renamed",
            "description": "Updated",
        },
    )
    assert c["description"] == "Updated"
    await call(
        client,
        "DELETE",
        f"/collections/{cid}",
        422,
        params={**operation(), "expected_revision": c["revision"], "confirm": False},
    )
    deletion = {**operation(), "expected_revision": c["revision"], "confirm": True}
    receipt = await call(client, "DELETE", f"/collections/{cid}", params=deletion)
    assert await call(client, "DELETE", f"/collections/{cid}", params=deletion) == receipt
    await call(client, "GET", f"/collections/{cid}", 404)
    assert (await entry(client, a))["favorite"]
    assert (await progress(client, sid))["session"]["progress"]["completed_canonical"] == 1
    assert (await entry(client, b))["status"] == "active"


async def test_tags_bulk_conflicts_and_account_isolation(account_client):
    client, owner, engine = account_client
    a = (await create(client))["library_entry"]["entry_id"]
    b = (await create(client, medium="reading", reading_type="manhwa"))["library_entry"]["entry_id"]
    tag = await call(client, "POST", "/tags", 201, json={**operation(), "name": "Adventure"})
    tid = tag["tag_id"]
    await call(client, "POST", "/tags", 409, json={**operation(), "name": "adventure"})
    before_a = await entry(client, a)
    added = await call(
        client,
        "POST",
        f"/library/{a}/tags/{tid}",
        json={
            **operation(),
            "expected_revision": before_a["revision"],
            "tag_revision": tag["revision"],
        },
    )
    assert added["entry"]["tag_ids"] == [tid]
    tag = (await call(client, "GET", "/tags"))["items"][0]
    assert (
        await bulk(client, [a, b], "apply_tag", target_id=tid, target_revision=tag["revision"])
    )["affected"] == 1
    tag = (await call(client, "GET", "/tags"))["items"][0]
    assert tag["entry_count"] == 2
    assert len((await call(client, "GET", f"/library?tag_id={tid}"))["items"]) == 2
    tag = await call(
        client,
        "PATCH",
        f"/tags/{tid}",
        json={**operation(), "name": "Fantasy", "expected_revision": tag["revision"]},
    )
    original = await entry(client, a)
    second = await entry(client, b)
    await call(
        client,
        "POST",
        "/library/bulk",
        409,
        json={
            **operation(),
            "entries": [
                {"entry_id": a, "expected_revision": original["revision"]},
                {"entry_id": b, "expected_revision": second["revision"] - 1},
            ],
            "action": "status",
            "status": "completed",
        },
    )
    assert await entry(client, a) == original
    c = await call(client, "POST", "/collections", 201, json={**operation(), "name": "Private"})
    other = uuid4()
    saved = app.dependency_overrides[authenticated_user]
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(other, uuid4())
    try:
        await call(client, "POST", "/me/bootstrap")
        await call(client, "GET", f"/collections/{c['collection_id']}", 404)
        await call(
            client,
            "PATCH",
            f"/tags/{tid}",
            404,
            json={**operation(), "expected_revision": tag["revision"], "name": "Foreign"},
        )
        foreign = (await create(client))["library_entry"]["entry_id"]
        await call(
            client,
            "POST",
            "/library/bulk",
            404,
            json={
                **operation(),
                "entries": [
                    {
                        "entry_id": foreign,
                        "expected_revision": (await entry(client, foreign))["revision"],
                    }
                ],
                "action": "apply_tag",
                "target_id": tid,
                "target_revision": tag["revision"],
            },
        )
        # Compound ownership is enforced even by the restricted DB role directly.
        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError

        async with engine.connect() as conn:
            try:
                async with conn.begin():
                    await conn.execute(
                        text("SELECT set_config('ani.user_id', :owner, true)"),
                        {"owner": str(other)},
                    )
                    with pytest.raises(IntegrityError):
                        await conn.execute(
                            text(
                                "INSERT INTO ani.entry_tags(user_id,entry_id,tag_id) "
                                "VALUES (:u,:e,:t)"
                            ),
                            {"u": other, "e": foreign, "t": tid},
                        )
            except IntegrityError:
                pass
    finally:
        app.dependency_overrides[authenticated_user] = saved
    assert owner
    assert (await bulk(client, [a], "remove_tag", target_id=tid, target_revision=tag["revision"]))[
        "affected"
    ] == 1
    tag = (await call(client, "GET", "/tags"))["items"][0]
    await call(
        client,
        "DELETE",
        f"/tags/{tid}",
        params={**operation(), "expected_revision": tag["revision"], "confirm": True},
    )
    assert (await entry(client, a))["tag_ids"] == [] and (await entry(client, b))["tag_ids"] == []


async def test_manual_franchise_relationships_and_correction(account_client):
    client, _, _ = account_client
    a = await create(client, episode_total=12)
    b = await create(client, medium="reading", reading_type="manhua", chapter_total=None)
    at = a["title"]["title_id"]
    bt = b["title"]["title_id"]
    group = await call(
        client,
        "POST",
        "/franchises",
        201,
        json={**operation(), "name": "Synthetic saga", "title_id": at},
    )
    gid = group["franchise_id"]
    await call(
        client,
        "POST",
        f"/franchises/{gid}/relations",
        422,
        json={
            **operation(),
            "expected_revision": group["revision"],
            "from_title_id": at,
            "to_title_id": at,
            "relation_type": "sequel",
        },
    )
    await call(
        client,
        "POST",
        f"/franchises/{gid}/relations",
        404,
        json={
            **operation(),
            "expected_revision": group["revision"],
            "from_title_id": at,
            "to_title_id": str(uuid4()),
            "relation_type": "sequel",
        },
    )
    body = {
        **operation(),
        "expected_revision": group["revision"],
        "from_title_id": at,
        "to_title_id": bt,
        "relation_type": "adaptation",
    }
    group = await call(client, "POST", f"/franchises/{gid}/relations", 201, json=body)
    assert await call(client, "POST", f"/franchises/{gid}/relations", 201, json=body) == group
    assert len(group["titles"]) == 2 and len(group["tracking"]) == 2
    relation = group["relations"][0]
    assert relation["verified"] is False and relation["provenance"] == "Manual relationship"
    assert group["titles"][1]["title_id"] in {at, bt}
    revised = await call(
        client,
        "PATCH",
        f"/franchises/{gid}/relations/{relation['relation_id']}",
        json={
            **operation(),
            "expected_revision": group["revision"],
            "relation_type": "alternative_version",
        },
    )
    assert revised["relations"][0]["relation_type"] == "alternative_version"
    outsider = uuid4()
    saved = app.dependency_overrides[authenticated_user]
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(outsider, uuid4())
    try:
        await call(client, "POST", "/me/bootstrap")
        await call(client, "GET", f"/franchises/{gid}", 404)
        assert (await call(client, "GET", "/franchises"))["items"] == []
    finally:
        app.dependency_overrides[authenticated_user] = saved
    group = await call(
        client,
        "DELETE",
        f"/franchises/{gid}/titles/{bt}",
        params={**operation(), "expected_revision": revised["revision"], "confirm": True},
    )
    assert len(group["titles"]) == 1 and not group["relations"]
    assert (await entry(client, b["library_entry"]["entry_id"]))["title"]["title_id"] == bt


async def test_manual_release_precision_timezone_and_rescheduling(account_client):
    client, _, _ = account_client
    me = await call(client, "GET", "/me")
    await call(
        client,
        "PATCH",
        "/me",
        json={
            **operation(),
            "expected_revision": me["revision"],
            "time_zone": "America/Los_Angeles",
        },
    )
    a = await create(client)
    title = a["title"]["title_id"]
    await call(
        client,
        "POST",
        "/releases",
        422,
        json={**operation(), "title_id": title, "certainty": "unknown", "release_on": "2027-01-01"},
    )
    event = await call(
        client,
        "POST",
        "/releases",
        201,
        json={
            **operation(),
            "title_id": title,
            "certainty": "confirmed",
            "release_at": "2027-01-02T01:30:00Z",
            "unit_label": "1",
        },
    )
    assert event["local_date"] == "2027-01-01" and event["provenance"] == "manual"
    unknown = await call(
        client,
        "POST",
        "/releases",
        201,
        json={**operation(), "title_id": title, "certainty": "unknown"},
    )
    assert unknown["local_date"] is None and unknown["release_at"] is None
    found = await call(
        client,
        "GET",
        "/releases",
        params={
            "from_date": "2027-01-01",
            "to_date": "2027-01-01",
            "tracked_only": True,
            "include_unknown": False,
        },
    )
    assert [item["release_id"] for item in found["items"]] == [event["release_id"]]
    event = await call(
        client,
        "PATCH",
        f"/releases/{event['release_id']}",
        json={
            **operation(),
            "expected_revision": event["revision"],
            "certainty": "tentative",
            "release_on": "2027-02-01",
            "release_state": "scheduled",
            "unit_label": "1",
        },
    )
    assert (
        event["release_state"] == "rescheduled" and event["previous_at"] == "2027-01-02T01:30:00Z"
    )
    event = await call(
        client,
        "PATCH",
        f"/releases/{event['release_id']}",
        json={
            **operation(),
            "expected_revision": event["revision"],
            "certainty": "tentative",
            "release_on": "2027-02-01",
            "release_state": "cancelled",
            "unit_label": "1",
        },
    )
    assert event["release_state"] == "cancelled"
    outsider = uuid4()
    original_auth = app.dependency_overrides[authenticated_user]
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(outsider, uuid4())
    try:
        await call(client, "POST", "/me/bootstrap")
        assert (await call(client, "GET", "/releases"))["items"] == []
        await call(
            client,
            "POST",
            "/releases",
            404,
            json={**operation(), "title_id": title, "certainty": "unknown"},
        )
        await call(
            client,
            "PATCH",
            f"/releases/{event['release_id']}",
            404,
            json={**operation(), "expected_revision": event["revision"], "certainty": "unknown"},
        )
    finally:
        app.dependency_overrides[authenticated_user] = original_auth
    assert (
        len(
            (
                await call(
                    client,
                    "GET",
                    "/releases",
                    params={"title_id": title, "from_date": "2027-02-01", "to_date": "2027-02-01"},
                )
            )["items"]
        )
        == 2
    )


async def test_metadata_refresh_retains_history_and_spoiler_preferences(account_client):
    client, _, _ = account_client
    a = await create(
        client, episode_total=2, synopsis="Synthetic private synopsis", content_rating="mature"
    )
    title = a["title"]["title_id"]
    eid = a["library_entry"]["entry_id"]
    session = await current(client, eid)
    sid = session["session_id"]
    await log(
        client,
        sid,
        session["revision"],
        "complete_unit",
        unit_id=(await progress(client, sid))["items"][0]["unit_id"],
    )
    before = await entry(client, eid)
    before = (
        await call(
            client,
            "PATCH",
            f"/library/{eid}",
            json={
                **operation(),
                "expected_revision": before["revision"],
                "favorite": True,
                "rating": 8,
                "private_notes": "private",
            },
        )
    )["entry"]
    collection = await call(
        client, "POST", "/collections", 201, json={**operation(), "name": "Refresh preservation"}
    )
    tag = await call(client, "POST", "/tags", 201, json={**operation(), "name": "Refresh tag"})
    await bulk(
        client,
        [eid],
        "add_collection",
        target_id=collection["collection_id"],
        target_revision=collection["revision"],
    )
    await bulk(client, [eid], "apply_tag", target_id=tag["tag_id"], target_revision=tag["revision"])
    before = await entry(client, eid)
    collection_before = await call(client, "GET", f"/collections/{collection['collection_id']}")
    tags_before = await call(client, "GET", "/tags")
    ledger = await call(client, "GET", "/activity")
    refresh = {**operation(), "expected_revision": a["title"]["revision"]}
    result = await call(client, "POST", f"/catalog/titles/{title}/refresh", json=refresh)
    assert result["status"] == "manual_title" and result["last_refreshed_at"] is None
    assert "start_date" in result["missing_fields"]
    assert await call(client, "POST", f"/catalog/titles/{title}/refresh", json=refresh) == result
    assert await entry(client, eid) == before and await call(client, "GET", "/activity") == ledger
    assert (
        await call(client, "GET", f"/collections/{collection['collection_id']}")
        == collection_before
    )
    assert await call(client, "GET", "/tags") == tags_before
    await call(
        client,
        "PATCH",
        f"/catalog/manual/{title}",
        json={**operation(), "expected_revision": a["title"]["revision"], "episode_total": 0},
    )
    status = await call(client, "GET", f"/catalog/titles/{title}/refresh")
    assert status["metadata_mismatch"]

    me = await call(client, "GET", "/me")
    saved = await call(
        client,
        "PATCH",
        "/me",
        json={
            **operation(),
            "expected_revision": me["revision"],
            "spoiler_protection": True,
            "mature_filter": "known_general_only",
        },
    )
    assert saved["preferences"]["mature_filter"] == "known_general_only"
    assert (await call(client, "GET", f"/catalog/titles/{title}"))["content_rating"] == "mature"
    # A fabricated provider response is used only as a synthetic stored-row test,
    # never as live metadata. No library entry references the temporary row.
    url = os.getenv("TEST_ADMIN_DATABASE_URL")
    assert url
    engine = create_async_engine(url)
    shared = uuid4()
    try:
        async with engine.begin() as conn:
            await conn.execute(
                insert(media_titles).values(
                    id=shared,
                    display_title="Local proof provider record",
                    medium="anime",
                    metadata_state="provider",
                )
            )
        record = await call(client, "GET", f"/catalog/titles/{shared}")
        disabled = await call(
            client,
            "POST",
            f"/catalog/titles/{shared}/refresh",
            json={**operation(), "expected_revision": record["revision"]},
        )
        assert disabled["status"] == "provider_disabled"
        assert await call(client, "GET", f"/catalog/titles/{shared}") == record
    finally:
        async with engine.begin() as conn:
            await conn.execute(delete(media_titles).where(media_titles.c.id == shared))
        await engine.dispose()
