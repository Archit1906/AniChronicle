"""Durable tracking commands. Event ledger and projection share one transaction."""

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import Page, PageQuery, RevisionCommand
from app.db.models import library_entries as entries
from app.db.models import media_titles as titles
from app.db.models import media_units as units
from app.db.models import progress_events as events
from app.db.models import tracking_sessions as sessions
from app.db.models import unit_progress as projections

from . import service as s


async def start(db: AsyncSession, subject: UUID, entry_id: UUID, body: d.SessionStart) -> d.Session:
    entry = await s.entry_row(db, entry_id)
    s.revision(entry, body.expected_revision, "library_entry")
    previous = await s.latest_session(db, entry_id)
    if previous and previous["status"] in ("active", "paused"):
        raise s.conflict("SESSION_ALREADY_OPEN", "This title already has an open session.")
    if body.mode == "first_pass" and previous:
        raise s.conflict("SESSION_EXISTS", "A prior session exists. Start another pass explicitly.")
    if body.mode == "repeat" and (previous is None or previous["status"] != "completed"):
        raise s.conflict(
            "SESSION_NOT_COMPLETED", "Complete the previous pass before starting another."
        )
    title = await s.title_row(db, entry["title_id"])
    await s.ensure_ordered_units(db, subject, title)
    result = await s.new_session(db, subject, entry, previous)
    await s.touch_entry(db, entry, status="active")
    return await s.session_view(db, result)


async def complete(db: AsyncSession, session_id: UUID, body: RevisionCommand) -> d.Session:
    session = await s.session_row(db, session_id)
    s.revision(session, body.expected_revision, "session")
    if session["status"] == "completed":
        return await s.session_view(db, session)
    if session["status"] not in ("active", "paused"):
        raise s.conflict("SESSION_CLOSED", "This pass is no longer open.")
    entry = await s.entry_row(db, session["entry_id"])
    result = await s.touch_session(
        db, session, status="completed", completed_at=s.now(), completion_recorded_at=s.now()
    )
    await s.touch_entry(db, entry, status="completed")
    return await s.session_view(db, result)


async def visible_unit(db: AsyncSession, title: s.Row, unit_id: UUID) -> s.Row:
    row = await s.one(
        db, select(units).where(units.c.title_id == title["id"], units.c.id == unit_id)
    )
    if row is None:
        raise s.unavailable()
    return row


async def explicit_unit(
    db: AsyncSession, subject: UUID, title: s.Row, kind: str, label: str, extra: bool
) -> s.Row:
    if (title["medium"] == "anime") != (kind == "episode"):
        raise s.invalid("The unit kind does not belong to this title.")
    key = s.normalized_unit_key(label)
    existing = [
        row
        for row in await s.rows(
            db,
            select(units).where(units.c.title_id == title["id"], units.c.unit_kind == kind),
        )
        if s.normalized_unit_key(row["unit_key"]) == key
    ]
    if len(existing) > 1:
        raise s.conflict(
            "AMBIGUOUS_UNIT", "Choose the specific recorded unit to resolve this label."
        )
    if existing:
        if existing[0]["is_extra"] != extra:
            raise s.invalid("This unit already exists with a different extra-unit classification.")
        return existing[0]
    if s.expected_total(title, kind) is not None and not extra:
        raise s.invalid("Choose an existing ordered unit within the declared total.")
    max_order = await db.scalar(
        select(func.max(units.c.order_key)).where(
            units.c.title_id == title["id"], units.c.unit_kind == kind
        )
    )
    return dict(
        (
            await db.execute(
                insert(units)
                .values(
                    title_id=title["id"],
                    owner_user_id=subject,
                    unit_kind=kind,
                    unit_key=key,
                    display_label=label.strip(),
                    order_key=s.numeric_order(key)
                    if not extra and s.numeric_order(key) is not None
                    else (max_order or 0) + 1000,
                    source="manual",
                    is_extra=extra,
                )
                .returning(units)
            )
        )
        .mappings()
        .one()
    )


async def apply_event(
    db: AsyncSession,
    subject: UUID,
    session: s.Row,
    unit: s.Row,
    payload: d.ProgressCommand,
    target: str,
    action: str,
    ordinal: int,
    reversal: s.Row | None = None,
) -> bool:
    current = await s.one(
        db,
        select(projections).where(
            projections.c.session_id == session["id"], projections.c.unit_id == unit["id"]
        ),
    )
    old_state = current["state"] if current else "unlogged"
    if reversal and (current is None or current["latest_event_id"] != reversal["id"]):
        raise s.conflict(
            "STALE_CORRECTION", "This event is no longer the latest change to its unit."
        )
    if old_state == target:
        return False
    event_id = uuid4()
    occurred_at, occurred_on, precision = (
        payload.occurred_at,
        payload.occurred_on,
        payload.time_precision,
    )
    completion_id = event_id if target == "completed" else None
    if reversal and target == "completed":
        # Restore the prior effective completion and its original recorded/occurred time.
        prior = await s.one(
            db,
            select(events)
            .where(
                events.c.session_id == session["id"],
                events.c.unit_id == unit["id"],
                events.c.to_state == "completed",
                events.c.action != "undo",
                events.c.id != reversal["id"],
                events.c.recorded_at <= reversal["recorded_at"],
            )
            .order_by(
                events.c.recorded_at.desc(), events.c.event_ordinal.desc(), events.c.id.desc()
            )
            .limit(1),
        )
        if prior is None:
            raise s.conflict("STALE_CORRECTION", "The original completion record is unavailable.")
        completion_id = prior["id"]
    await db.execute(
        insert(events).values(
            id=event_id,
            user_id=subject,
            title_id=session["title_id"],
            session_id=session["id"],
            unit_id=unit["id"],
            operation_id=payload.operation_id,
            event_ordinal=ordinal,
            recorded_at=s.now(),
            action=action,
            from_state=old_state,
            to_state=target,
            occurred_at=occurred_at,
            occurred_on=occurred_on,
            time_precision=precision,
            reverses_event_id=reversal["id"] if reversal else None,
        )
    )
    values = {
        "state": target,
        "latest_event_id": event_id,
        "completion_event_id": completion_id,
        "updated_at": s.now(),
    }
    await db.execute(
        insert(projections)
        .values(
            user_id=subject,
            title_id=session["title_id"],
            session_id=session["id"],
            unit_id=unit["id"],
            **values,
        )
        .on_conflict_do_update(
            index_elements=[projections.c.session_id, projections.c.unit_id], set_=values
        )
    )
    return True


async def ordered_range(
    db: AsyncSession, title: s.Row, session: s.Row, target: s.Row
) -> list[s.Row]:
    if target["is_extra"] or not s.within_known_total(title, target):
        raise s.invalid("Choose an ordered canonical unit within the declared total.")
    result = await s.rows(
        db,
        s.unit_statement(title["id"], session["id"]).where(
            units.c.unit_kind == target["unit_kind"], units.c.is_extra.is_(False)
        ),
    )
    target_order = (s.unit_order(target), target["id"])
    selected = sorted(
        (
            unit
            for unit in result
            if (s.unit_order(unit), unit["id"]) <= target_order
            and unit["state"] != "completed"
            and s.within_known_total(title, unit)
        ),
        key=lambda unit: (s.unit_order(unit), unit["id"]),
    )
    if len(selected) > 100:
        raise s.invalid("Choose a range containing at most 100 uncompleted canonical units.")
    return selected


def validate_unit_bound(title: s.Row, unit: s.Row) -> None:
    if not s.within_known_total(title, unit):
        raise s.invalid("Unit is outside the declared canonical total.")


async def log(
    db: AsyncSession, subject: UUID, session_id: UUID, body: d.ProgressCommand
) -> d.ProgressResult:
    session = await s.session_row(db, session_id)
    s.revision(session, body.expected_revision, "session")
    entry = await s.entry_row(db, session["entry_id"])
    title = await s.title_row(db, session["title_id"])
    if session["status"] not in ("active", "paused") and body.action not in (
        "clear_unit",
        "undo_event",
    ):
        raise s.conflict("SESSION_CLOSED", "Start an open pass before logging new consumption.")
    reversal = None
    action = "complete"
    target = "completed"
    selected: list[s.Row]
    if body.action == "undo_event":
        reversal = await s.one(
            db,
            select(events).where(events.c.id == body.event_id, events.c.session_id == session_id),
        )
        if reversal is None:
            raise s.unavailable()
        if reversal["action"] == "undo":
            raise s.conflict("UNDO_UNAVAILABLE", "An undo event cannot be undone in this release.")
        selected = [await visible_unit(db, title, reversal["unit_id"])]
        target = reversal["from_state"] or "unlogged"
        action = "undo"
    elif body.action == "complete_label":
        assert body.unit_kind is not None and body.unit_label is not None
        selected = [
            await explicit_unit(db, subject, title, body.unit_kind, body.unit_label, body.is_extra)
        ]
    elif body.action == "complete_units":
        selected = [await visible_unit(db, title, item) for item in body.unit_ids or []]
    else:
        assert body.unit_id is not None
        unit = await visible_unit(db, title, body.unit_id)
        selected = (
            await ordered_range(db, title, session, unit)
            if body.action == "complete_through"
            else [unit]
        )
        if body.action == "skip_unit":
            action, target = "skip", "skipped"
        elif body.action == "clear_unit":
            action, target = "clear", "unlogged"
    changed = False
    for index, unit in enumerate(selected):
        if action == "complete":
            validate_unit_bound(title, unit)
        if await apply_event(db, subject, session, unit, body, target, action, index, reversal):
            changed = True
    progress = await s.summary(db, title, session)
    if changed:
        session_changes: dict[str, Any] = {
            "resume_unit_id": progress.resume_unit.unit_id if progress.resume_unit else None
        }
        if action == "complete" and session["status"] == "paused":
            session_changes["status"] = "active"
            session_changes["started_at"] = session["started_at"] or s.now()
        session = await s.touch_session(db, session, **session_changes)
        entry_changes = (
            {"status": "active"}
            if action == "complete" and entry["status"] in ("planned", "on_hold")
            else {}
        )
        await s.touch_entry(db, entry, **entry_changes)
    return d.ProgressResult(
        operation_id=body.operation_id,
        outcome="applied" if changed else "no_change",
        revision=session["revision"],
        session_id=session["id"],
        progress=progress,
    )


async def progress_page(db: AsyncSession, session_id: UUID, query: PageQuery) -> d.SessionProgress:
    session = await s.session_row(db, session_id)
    stmt = s.unit_statement(session["title_id"], session_id).order_by(
        units.c.unit_kind, units.c.order_key, units.c.id
    )
    found, cursor = await s.page_rows(db, stmt, query)
    return d.SessionProgress(
        session=await s.session_view(db, session),
        items=[s.unit_view(row) for row in found],
        next_cursor=cursor,
        has_more=cursor is not None,
    )


async def history(db: AsyncSession, query: d.DateRange) -> Page[d.ActivityEvent]:
    stmt = (
        select(
            *events.c,
            sessions.c.entry_id,
            units.c.display_label,
            units.c.unit_kind,
            projections.c.latest_event_id,
            entries.c.archived_at,
        )
        .join(sessions, sessions.c.id == events.c.session_id)
        .join(units, units.c.id == events.c.unit_id)
        .join(titles, titles.c.id == events.c.title_id)
        .join(entries, entries.c.id == sessions.c.entry_id)
        .outerjoin(
            projections,
            and_(
                projections.c.session_id == events.c.session_id,
                projections.c.unit_id == events.c.unit_id,
            ),
        )
        .where(titles.c.metadata_state != "fixture")
    )
    day = func.coalesce(events.c.occurred_on, func.date(events.c.occurred_at))
    if query.from_date:
        stmt = stmt.where(day >= query.from_date)
    if query.to_date:
        stmt = stmt.where(day <= query.to_date)
    found, cursor = await s.page_rows(
        db, stmt.order_by(events.c.recorded_at.desc(), events.c.id.desc()), query
    )
    result = [
        d.ActivityEvent(
            event_id=row["id"],
            entry_id=row["entry_id"],
            session_id=row["session_id"],
            title=await s.title_view(db, await s.title_row(db, row["title_id"])),
            action=row["action"],
            unit_label=row["display_label"],
            unit_id=row["unit_id"],
            unit_kind=row["unit_kind"],
            undo_eligible=row["latest_event_id"] == row["id"]
            and row["action"] != "undo"
            and row["archived_at"] is None,
            occurred_at=row["occurred_at"],
            occurred_on=row["occurred_on"],
            time_precision=row["time_precision"],
            recorded_at=row["recorded_at"],
        )
        for row in found
    ]
    return Page[d.ActivityEvent](items=result, next_cursor=cursor, has_more=cursor is not None)


async def dashboard(db: AsyncSession) -> d.Dashboard:
    source = entries.join(titles, titles.c.id == entries.c.title_id)
    visible = and_(entries.c.archived_at.is_(None), titles.c.metadata_state != "fixture")
    totals = await s.rows(
        db,
        select(entries.c.status, titles.c.medium, func.count().label("count"))
        .select_from(source)
        .where(visible)
        .group_by(entries.c.status, titles.c.medium),
    )
    counts = {
        label: sum(row["count"] for row in totals if row["status"] == label)
        for label in ("planned", "active", "completed", "on_hold", "dropped")
    }
    watching = sum(
        row["count"] for row in totals if row["status"] == "active" and row["medium"] == "anime"
    )
    reading = counts["active"] - watching
    items = []
    for medium in ("anime", "reading"):
        found = await s.rows(
            db,
            select(*entries.c)
            .select_from(source)
            .where(visible, entries.c.status == "active", titles.c.medium == medium)
            .order_by(entries.c.updated_at.desc(), entries.c.id)
            .limit(10),
        )
        items.extend([await s.entry_view(db, row) for row in found])
    recent = await history(db, d.DateRange(limit=20))
    completed_sessions = await db.scalar(
        select(func.count())
        .select_from(sessions.join(titles, titles.c.id == sessions.c.title_id))
        .where(sessions.c.status == "completed", titles.c.metadata_state != "fixture")
    )
    return d.Dashboard(
        **counts,
        completed_sessions=completed_sessions or 0,
        watching=watching,
        reading=reading,
        continue_items=items,
        recent_activity=recent.items,
    )
