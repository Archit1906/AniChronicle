"""Real PostgreSQL role and invariant tests, never SQLite."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.session import owned_transaction
from scripts.seed_dev import (
    ANIME,
    ENTRY_A,
    ENTRY_B,
    MANHWA,
    PRIVATE_A,
    PRIVATE_B,
    SESSION_A,
    SESSION_B,
    UNIT,
    UNIT_B,
    VOLUME,
    A,
    B,
)

pytestmark = pytest.mark.postgres


@pytest.fixture
def db():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL unavailable; real PostgreSQL required")
    engine = create_engine(url, pool_size=1, max_overflow=0)
    with engine.connect() as conn:
        trans = conn.begin()
        assert conn.scalar(text("SELECT current_user")) == "ani_app"
        conn.execute(text("SELECT set_config('ani.user_id', :id, true)"), {"id": str(A)})
        try:
            yield conn
        finally:
            trans.rollback()
    engine.dispose()


def reject(db, sql, params):
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text(sql), params)


def test_schema_and_scope(db):
    assert db.scalar(text("SELECT ani.schema_revision()")) == "0007_library_organization"
    assert db.scalar(text("SELECT count(*) FROM ani.profiles")) == 1
    assert db.scalar(text("SELECT count(*) FROM ani.library_entries")) == 1
    assert (
        db.scalar(text("SELECT count(*) FROM ani.media_titles WHERE id=:id"), {"id": PRIVATE_A})
        == 1
    )
    assert (
        db.scalar(text("SELECT count(*) FROM ani.media_titles WHERE id=:id"), {"id": PRIVATE_B})
        == 0
    )
    assert db.scalar(text("SELECT count(*) FROM ani.media_units WHERE id=:id"), {"id": UNIT_B}) == 0
    assert (
        db.scalar(text("SELECT count(*) FROM ani.library_entries WHERE id=:id"), {"id": ENTRY_B})
        == 0
    )
    assert (
        db.execute(
            text("UPDATE ani.library_entries SET favorite=true WHERE id=:id"), {"id": ENTRY_B}
        ).rowcount
        == 0
    )


def test_duplicate_and_cross_owner_entry(db):
    q = "INSERT INTO ani.library_entries(user_id,title_id) VALUES (:u,:t)"
    reject(db, q, {"u": A, "t": MANHWA})
    reject(db, q, {"u": A, "t": PRIVATE_B})
    reject(db, q, {"u": B, "t": ANIME})


def test_invalid_rating_and_unknown_total(db):
    q = "UPDATE ani.library_entries SET rating=:r WHERE id=:id"
    for value in ("8.4", "8.49", "10.5", "-1"):
        reject(db, q, {"r": value, "id": ENTRY_A})
    db.execute(text(q), {"r": "8.5", "id": ENTRY_A})
    assert (
        db.scalar(text("SELECT rating FROM ani.library_entries WHERE id=:id"), {"id": ENTRY_A})
        == 8.5
    )
    assert (
        db.scalar(text("SELECT chapter_total FROM ani.media_titles WHERE id=:id"), {"id": MANHWA})
        is None
    )


def test_one_open_session_and_cross_owner_fk(db):
    q = """INSERT INTO ani.tracking_sessions(user_id,entry_id,title_id,session_number,status)
           VALUES (:u,:e,:t,3,'paused')"""
    reject(db, q, {"u": A, "e": ENTRY_A, "t": MANHWA})
    reject(db, q, {"u": A, "e": ENTRY_B, "t": MANHWA})
    reject(
        db,
        "UPDATE ani.tracking_sessions SET resume_unit_id=:unit WHERE id=:id",
        {"unit": UNIT_B, "id": SESSION_A},
    )


def test_fractional_volume_and_medium_constraints(db):
    assert (
        db.scalar(text("SELECT display_label FROM ani.media_units WHERE id=:id"), {"id": UNIT})
        == "12.5"
    )
    assert (
        db.scalar(text("SELECT unit_kind FROM ani.media_units WHERE id=:id"), {"id": VOLUME})
        == "volume"
    )
    q = """INSERT INTO ani.media_units
           (title_id,owner_user_id,unit_kind,unit_key,display_label,order_key)
           VALUES (:t,:u,:kind,:key,:key,42)"""
    reject(db, q, {"t": MANHWA, "u": A, "kind": "chapter", "key": "12.5"})
    reject(db, q, {"t": ANIME, "u": A, "kind": "chapter", "key": "1"})
    reject(db, q, {"t": PRIVATE_B, "u": A, "kind": "chapter", "key": "1"})
    db.execute(text(q), {"t": MANHWA, "u": A, "kind": "chapter", "key": "0"})


def test_event_identity_and_projection(db):
    operation = uuid4()
    event = uuid4()
    q = """INSERT INTO ani.sync_operations(user_id,operation_id,operation_kind,request_fingerprint)
           VALUES (:u,:o,'complete_unit','test-fingerprint')"""
    db.execute(text(q), {"u": A, "o": operation})
    reject(db, q, {"u": A, "o": operation})
    q = """INSERT INTO ani.progress_events(id,user_id,title_id,session_id,unit_id,operation_id,
           event_ordinal,action,to_state,time_precision)
           VALUES (:id,:u,:t,:s,:unit,:o,:ord,'complete','completed','unknown')"""
    vals = dict(id=event, u=A, t=MANHWA, s=SESSION_A, unit=UNIT, o=operation, ord=0)
    db.execute(text(q), vals)
    reject(db, q, {**vals, "id": uuid4()})
    reject(db, q, {**vals, "id": uuid4(), "s": SESSION_B, "ord": 1})
    reject(db, q, {**vals, "id": uuid4(), "unit": UNIT_B, "ord": 2})
    assert (
        db.scalar(text("SELECT occurred_at FROM ani.progress_events WHERE id=:id"), {"id": event})
        is None
    )
    p = """INSERT INTO ani.unit_progress(user_id,title_id,session_id,unit_id,state,
          latest_event_id,completion_event_id) VALUES (:u,:t,:s,:unit,'completed',:id,:id)"""
    db.execute(text(p), vals)
    reject(db, p, vals)
    reject(db, "UPDATE ani.progress_events SET to_state='skipped' WHERE id=:id", {"id": event})
    reject(
        db,
        "UPDATE ani.unit_progress SET state='skipped',completion_event_id=NULL "
        "WHERE latest_event_id=:id",
        {"id": event},
    )


def test_private_scope_immutable_and_no_shared_write(db):
    reject(db, "UPDATE ani.media_titles SET owner_user_id=NULL WHERE id=:id", {"id": PRIVATE_A})
    assert (
        db.execute(
            text("UPDATE ani.media_titles SET display_title='bad' WHERE id=:id"), {"id": MANHWA}
        ).rowcount
        == 0
    )
    reject(
        db,
        "INSERT INTO ani.media_titles(display_title,medium,metadata_state) "
        "VALUES ('x','anime','provider')",
        {},
    )


async def test_pooled_identity_is_transaction_local():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL unavailable")
    engine = create_async_engine(url, pool_size=1, max_overflow=0)
    try:
        async with owned_transaction(A, engine) as session:
            assert await session.scalar(text("SELECT count(*) FROM ani.library_entries")) == 1
            assert await session.scalar(text("SELECT ani.account_id()")) == A
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT ani.account_id()")) is None
            assert await conn.scalar(text("SELECT count(*) FROM ani.library_entries")) == 0
            assert await conn.scalar(text("SELECT count(*) FROM ani.media_titles")) == 0
        async with owned_transaction(B, engine) as session:
            assert await session.scalar(text("SELECT ani.account_id()")) == B
            assert await session.scalar(text("SELECT id FROM ani.library_entries")) == ENTRY_B
    finally:
        await engine.dispose()
