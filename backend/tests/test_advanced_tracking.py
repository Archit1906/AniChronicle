"""Phase 6A acceptance against real PostgreSQL using private synthetic accounts."""

from uuid import uuid4

import pytest
from test_phase5_acceptance import account_client as account_client
from test_phase5_acceptance import call, create, current, log, operation, progress

from app.main import app
from app.modules.auth.verification import AuthenticatedUser, authenticated_user

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]


async def add_unit(client, title, entry, kind, label, order, **fields):
    saved = await call(client, "GET", f"/library/{entry}")
    body = {
        **operation(),
        "expected_revision": saved["revision"],
        "unit_kind": kind,
        "unit_key": label,
        "display_label": label,
        "order_key": order,
        **fields,
    }
    path = f"/catalog/titles/{title}/units"
    unit = await call(client, "POST", path, 201, json=body)
    assert await call(client, "POST", path, 201, json=body) == unit
    return unit


async def test_private_edition_units_and_independent_volume_history(account_client):
    client, _, _ = account_client
    created = await create(client, medium="reading", reading_type="manhwa", volume_total=None)
    title, entry = created["title"]["title_id"], created["library_entry"]["entry_id"]
    zero = await add_unit(client, title, entry, "chapter", "0", 0, unit_class="prologue")
    fractional = await add_unit(client, title, entry, "chapter", "12.5", 12500)
    bonus = await add_unit(
        client,
        title,
        entry,
        "chapter",
        "12.5",
        12501,
        edition="Deluxe",
        unit_class="bonus",
        is_extra=True,
    )
    volume = await add_unit(client, title, entry, "volume", "1", 1000)
    assert zero["unit_id"] != fractional["unit_id"] != bonus["unit_id"]
    assert bonus["edition"] == "Deluxe" and bonus["private"]
    saved = await call(client, "GET", f"/library/{entry}")
    await call(
        client,
        "POST",
        f"/catalog/titles/{title}/units",
        409,
        json={
            **operation(),
            "expected_revision": saved["revision"],
            "unit_kind": "chapter",
            "unit_key": "012.50",
            "display_label": "012.50",
            "order_key": 12500,
        },
    )
    patch = await call(
        client,
        "PATCH",
        f"/catalog/titles/{title}/units/{bonus['unit_id']}",
        json={
            **operation(),
            "expected_revision": bonus["revision"],
            "display_label": "Bonus 12.5",
            "order_key": 12502,
            "unit_class": "bonus",
        },
    )
    assert patch["unit_id"] == bonus["unit_id"] and patch["edition"] == "Deluxe"
    session = await current(client, entry)
    sid = session["session_id"]
    result = await log(
        client,
        sid,
        session["revision"],
        "complete_units",
        unit_ids=[zero["unit_id"], fractional["unit_id"], bonus["unit_id"]],
    )
    assert (
        result["progress"]["completed_canonical"] == 2
        and result["progress"]["completed_extras"] == 1
    )
    result = await log(client, sid, result["revision"], "complete_unit", unit_id=volume["unit_id"])
    assert result["volume_progress"]["completed_canonical"] == 1
    assert (
        result["volume_progress"]["percentage"] is None
        and result["progress"]["completed_canonical"] == 2
    )
    await call(
        client,
        "POST",
        f"/sessions/{sid}/complete",
        json={**operation(), "expected_revision": result["revision"]},
    )
    saved = await call(client, "GET", f"/library/{entry}")
    repeat = await call(
        client,
        "POST",
        f"/library/{entry}/sessions",
        201,
        json={**operation(), "expected_revision": saved["revision"], "mode": "repeat"},
    )
    assert repeat["session_number"] == 2 and repeat["progress"]["completed_canonical"] == 0
    assert repeat["volume_progress"]["completed_canonical"] == 0
    dash = await call(client, "GET", "/dashboard")
    assert dash["historical_completed_titles"] == 1 and dash["completed_sessions"] == 1
    old = (await progress(client, sid))["session"]
    assert (
        old["progress"]["completed_canonical"] == 2
        and old["volume_progress"]["completed_canonical"] == 1
    )
    saved = await call(client, "GET", f"/library/{entry}")
    await call(
        client,
        "POST",
        f"/library/{entry}/sessions",
        409,
        json={**operation(), "expected_revision": saved["revision"], "mode": "repeat"},
    )


async def test_range_skip_batch_clear_and_all_or_nothing_undo(account_client):
    client, _, _ = account_client
    created = await create(client, episode_total=5)
    entry = created["library_entry"]["entry_id"]
    session = await current(client, entry)
    sid = session["session_id"]
    items = (await progress(client, sid))["items"]
    ids = [unit["unit_id"] for unit in items]
    preview = await call(
        client,
        "POST",
        f"/sessions/{sid}/progress/preview",
        json={
            "expected_revision": session["revision"],
            "from_unit_id": ids[1],
            "to_unit_id": ids[3],
            "action": "complete",
        },
    )
    assert (
        preview["affected_unit_ids"] == ids[1:4]
        and preview["progress_after"]["completed_canonical"] == 3
    )
    body = {
        **operation(),
        "expected_revision": session["revision"],
        "action": "complete_range",
        "from_unit_id": ids[1],
        "unit_id": ids[3],
    }
    command = await call(client, "POST", f"/sessions/{sid}/progress", json=body)
    assert await call(client, "POST", f"/sessions/{sid}/progress", json=body) == command
    assert command["progress"]["resume_unit"]["unit_id"] == ids[0]
    skipped = await log(client, sid, command["revision"], "skip_units", unit_ids=[ids[0], ids[4]])
    assert skipped["progress"]["skipped"] == 2
    cleared = await log(
        client, sid, skipped["revision"], "clear_range", from_unit_id=ids[2], unit_id=ids[3]
    )
    snapshot = await progress(client, sid)
    await call(
        client,
        "POST",
        f"/sessions/{sid}/progress",
        409,
        json={
            **operation(),
            "expected_revision": cleared["revision"],
            "action": "undo_operation",
            "target_operation_id": body["operation_id"],
        },
    )
    assert await progress(client, sid) == snapshot
    restored = await log(
        client,
        sid,
        cleared["revision"],
        "undo_operation",
        target_operation_id=cleared["operation_id"],
    )
    assert restored["progress"]["completed_canonical"] == 3
    await call(
        client,
        "POST",
        f"/sessions/{sid}/progress",
        404,
        json={
            **operation(),
            "expected_revision": restored["revision"],
            "action": "clear_units",
            "unit_ids": [ids[1], str(uuid4())],
        },
    )
    assert (await progress(client, sid))["session"]["progress"]["completed_canonical"] == 3


async def test_historical_date_note_supersession_and_timezone_filters(account_client):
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
    created = await create(client, episode_total=3)
    entry = created["library_entry"]["entry_id"]
    title = created["title"]["title_id"]
    session = await current(client, entry)
    sid = session["session_id"]
    ids = [unit["unit_id"] for unit in (await progress(client, sid))["items"]]
    result = await log(
        client,
        sid,
        session["revision"],
        "complete_unit",
        unit_id=ids[0],
        time_precision="instant",
        occurred_at="2024-01-02T01:30:00Z",
        personal_note="Earlier viewing",
    )
    event = (await call(client, "GET", "/activity"))["items"][0]
    assert event["local_date"] == "2024-01-01" and event["personal_note"] == "Earlier viewing"
    assert (
        len(
            (
                await call(
                    client,
                    "GET",
                    "/activity",
                    params={
                        "from_date": "2024-01-01",
                        "to_date": "2024-01-01",
                        "title_id": title,
                        "session_id": sid,
                        "medium": "anime",
                        "action": "complete",
                    },
                )
            )["items"]
        )
        == 1
    )
    corrected = await log(
        client,
        sid,
        result["revision"],
        "correct_event",
        event_id=event["event_id"],
        time_precision="date",
        occurred_on="2023-12-31",
        personal_note="Corrected note",
    )
    unit = (await progress(client, sid))["items"][0]
    assert unit["completed_on"] == "2023-12-31" and unit["personal_note"] == "Corrected note"
    assert corrected["progress"]["completed_canonical"] == 1
    event2 = (await call(client, "GET", "/activity?action=correct"))["items"][0]
    assert event2["correction_eligible"]
    reverted = await log(
        client, sid, corrected["revision"], "undo_event", event_id=event2["event_id"]
    )
    unit = (await progress(client, sid))["items"][0]
    assert (
        unit["completed_at"] == "2024-01-02T01:30:00Z"
        and unit["personal_note"] == "Earlier viewing"
    )
    unknown = await log(
        client,
        sid,
        reverted["revision"],
        "complete_unit",
        unit_id=ids[1],
        personal_note="Unknown date",
    )
    page = await call(client, "GET", "/activity", params={"limit": 1})
    await log(
        client,
        sid,
        unknown["revision"],
        "complete_unit",
        unit_id=ids[2],
        time_precision="date",
        occurred_on="2024-01-01",
    )
    later = await call(
        client, "GET", "/activity", params={"limit": 1, "cursor": page["next_cursor"]}
    )
    assert later["items"][0]["event_id"] != page["items"][0]["event_id"]
    unknown_events = (await call(client, "GET", "/activity?unknown_date=true"))["items"]
    assert any(
        item["unit_id"] == ids[1] and item["occurred_on"] is None and item["occurred_at"] is None
        for item in unknown_events
    )
    await call(client, "GET", "/activity?cursor=offset:1", 422)


async def test_historical_closed_pass_and_account_boundaries(account_client):
    client, owner, _ = account_client
    created = await create(client, episode_total=2)
    title = created["title"]["title_id"]
    entry = created["library_entry"]["entry_id"]
    session = await current(client, entry)
    sid = session["session_id"]
    ova = await add_unit(
        client, title, entry, "episode", "OVA 1", 3000, unit_class="ova", is_extra=True
    )
    session = await current(client, entry)
    done = await call(
        client,
        "POST",
        f"/sessions/{sid}/complete",
        json={**operation(), "expected_revision": session["revision"]},
    )
    historic = await log(
        client,
        sid,
        done["revision"],
        "complete_unit",
        unit_id=ova["unit_id"],
        historical_session=True,
        personal_note="Earlier OVA",
    )
    assert historic["progress"]["completed_extras"] == 1
    assert (await current(client, entry))["status"] == "completed"
    assert (await call(client, "GET", f"/library/{entry}"))["status"] == "completed"
    original = app.dependency_overrides[authenticated_user]
    uuid4_other = uuid4()
    app.dependency_overrides[authenticated_user] = lambda: AuthenticatedUser(uuid4_other, uuid4())
    try:
        await call(client, "POST", "/me/bootstrap")
        await call(client, "GET", f"/sessions/{sid}/progress", 404)
        await call(
            client,
            "PATCH",
            f"/catalog/titles/{title}/units/{ova['unit_id']}",
            404,
            json={
                **operation(),
                "expected_revision": ova["revision"],
                "display_label": "Other",
                "order_key": 0,
            },
        )
        await call(
            client,
            "POST",
            f"/sessions/{sid}/progress",
            404,
            json={
                **operation(),
                "expected_revision": historic["revision"],
                "action": "undo_operation",
                "target_operation_id": historic["operation_id"],
            },
        )
        assert (await call(client, "GET", f"/activity?title_id={title}"))["items"] == []
    finally:
        app.dependency_overrides[authenticated_user] = original
    assert owner
    assert (await progress(client, sid))["session"]["progress"]["completed_extras"] == 1
