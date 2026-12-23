"""Durable tracking commands. Event ledger and projection share one transaction."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import Page, PageQuery, RevisionCommand
from app.db.models import library_entries as entries
from app.db.models import media_titles as titles
from app.db.models import media_units as units
from app.db.models import profiles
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
        if row["edition"] is None
        and (
            s.normalized_unit_key(row["unit_key"]) == key
            or s.normalized_unit_key(row["display_label"]) == key
        )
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
    if old_state == target and action not in ("correct", "undo"):
        return False
    event_id = uuid4()
    occurred_at, occurred_on, precision = (
        payload.occurred_at,
        payload.occurred_on,
        payload.time_precision,
    )
    completion_id = event_id if target == "completed" else None
    if (
        reversal
        and action == "undo"
        and target == "completed"
        and reversal["previous_completion_event_id"] is not None
    ):
        completion_id = reversal["previous_completion_event_id"]
    elif reversal and action == "undo" and target == "completed":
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
            previous_completion_event_id=current["completion_event_id"] if current else None,
            personal_note=payload.personal_note
            if "personal_note" in payload.model_fields_set or action != "correct"
            else (
                await db.scalar(
                    select(events.c.personal_note).where(
                        events.c.id == current["completion_event_id"]
                    )
                )
                if current
                else None
            ),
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
    db: AsyncSession,
    title: s.Row,
    session: s.Row,
    target: s.Row,
    start_unit: s.Row | None = None,
    *,
    clear: bool = False,
) -> list[s.Row]:
    if target["is_extra"] or (not clear and not s.within_known_total(title, target)):
        raise s.invalid("Choose an ordered canonical unit within the declared total.")
    result = await s.rows(
        db,
        s.unit_statement(title["id"], session["id"]).where(
            units.c.unit_kind == target["unit_kind"], units.c.is_extra.is_(False)
        ),
    )
    target_order = (s.unit_order(target), target["id"])
    start_order = (s.unit_order(start_unit), start_unit["id"]) if start_unit else None
    if start_unit and (
        start_unit["unit_kind"] != target["unit_kind"]
        or start_unit["is_extra"]
        or (start_order is not None and start_order > target_order)
    ):
        raise s.invalid("Choose an ordered range of the same canonical unit kind.")
    selected = sorted(
        (
            unit
            for unit in result
            if (s.unit_order(unit), unit["id"]) <= target_order
            and (start_order is None or (s.unit_order(unit), unit["id"]) >= start_order)
            and (
                unit["state"] in ("completed", "skipped") if clear else unit["state"] != "completed"
            )
            and (clear or s.within_known_total(title, unit))
        ),
        key=lambda unit: (s.unit_order(unit), unit["id"]),
    )
    if len(selected) > 100:
        raise s.invalid("Choose a range containing at most 100 changed canonical units.")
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
    if body.occurred_at and body.occurred_at > s.now():
        raise s.invalid("Occurrence timestamp cannot be in the future.")
    if body.occurred_on:
        zone = await db.scalar(select(profiles.c.time_zone))
        if body.occurred_on > s.now().astimezone(ZoneInfo(zone or "UTC")).date():
            raise s.invalid("Occurrence date cannot be in the future.")
    if (
        session["status"] not in ("active", "paused")
        and body.action
        not in (
            "clear_unit",
            "clear_units",
            "clear_range",
            "undo_event",
            "undo_operation",
            "correct_event",
        )
        and not body.historical_session
    ):
        raise s.conflict("SESSION_CLOSED", "Confirm historical logging for this closed pass.")
    action, target = "complete", "completed"
    selected: list[s.Row]
    reversals: dict[UUID, s.Row] = {}
    if body.action in ("undo_event", "undo_operation", "correct_event"):
        statement = select(events).where(events.c.session_id == session_id)
        statement = (
            statement.where(events.c.operation_id == body.target_operation_id)
            if body.action == "undo_operation"
            else statement.where(events.c.id == body.event_id)
        )
        found = await s.rows(db, statement.order_by(events.c.event_ordinal))
        if not found:
            raise s.unavailable()
        if len(found) > 100:
            raise s.invalid("Too many events in this operation.")
        selected = []
        for event in found:
            unit = await visible_unit(db, title, event["unit_id"])
            current = await s.one(
                db,
                select(projections).where(
                    projections.c.session_id == session_id, projections.c.unit_id == unit["id"]
                ),
            )
            if current is None:
                raise s.conflict("STALE_CORRECTION", "No effective unit event exists.")
            if body.action == "correct_event":
                if current["state"] != "completed" or current["completion_event_id"] != event["id"]:
                    raise s.conflict("STALE_CORRECTION", "Choose the effective completion event.")
                latest = await s.one(
                    db, select(events).where(events.c.id == current["latest_event_id"])
                )
                assert latest is not None
                reversals[unit["id"]] = latest
                action, target = "correct", "completed"
            else:
                if event["action"] == "undo" or current["latest_event_id"] != event["id"]:
                    raise s.conflict(
                        "UNDO_UNAVAILABLE",
                        "Every selected event must still be the latest change for its unit.",
                    )
                reversals[unit["id"]] = event
                action = "undo"
            selected.append(unit)
    elif body.action == "complete_label":
        assert body.unit_kind is not None and body.unit_label is not None
        selected = [
            await explicit_unit(db, subject, title, body.unit_kind, body.unit_label, body.is_extra)
        ]
    elif body.action in ("complete_units", "skip_units", "clear_units"):
        selected = [await visible_unit(db, title, item) for item in body.unit_ids or []]
    else:
        assert body.unit_id is not None
        unit = await visible_unit(db, title, body.unit_id)
        if body.action in ("complete_through", "complete_range", "clear_range"):
            first = await visible_unit(db, title, body.from_unit_id) if body.from_unit_id else None
            selected = await ordered_range(
                db, title, session, unit, first, clear=body.action == "clear_range"
            )
        else:
            selected = [unit]
    if body.action in ("skip_unit", "skip_units"):
        action, target = "skip", "skipped"
    elif body.action in ("clear_unit", "clear_units", "clear_range"):
        action, target = "clear", "unlogged"
    changed = False
    for index, unit in enumerate(selected):
        if action in ("complete", "skip"):
            validate_unit_bound(title, unit)
        reversal = reversals.get(unit["id"])
        unit_target = (
            (reversal["from_state"] or "unlogged") if action == "undo" and reversal else target
        )
        if await apply_event(
            db, subject, session, unit, body, unit_target, action, index, reversal
        ):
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
            if action == "complete"
            and session["status"] in ("active", "paused")
            and entry["status"] in ("planned", "on_hold")
            else {}
        )
        await s.touch_entry(db, entry, **entry_changes)
    return d.ProgressResult(
        operation_id=body.operation_id,
        outcome="applied" if changed else "no_change",
        revision=session["revision"],
        session_id=session["id"],
        progress=progress,
        volume_progress=await s.summary(db, title, session, "volume")
        if title["medium"] == "reading"
        else None,
    )


async def range_preview(
    db: AsyncSession, session_id: UUID, body: d.RangePreview
) -> d.RangePreviewResult:
    session = await s.session_row(db, session_id)
    s.revision(session, body.expected_revision, "session")
    title = await s.title_row(db, session["title_id"])
    first = await visible_unit(db, title, body.from_unit_id)
    last = await visible_unit(db, title, body.to_unit_id)
    affected = await ordered_range(db, title, session, last, first, clear=body.action == "clear")
    ids = [unit["id"] for unit in affected]
    rows = await s.rows(
        db, s.unit_statement(title["id"], session_id).where(units.c.unit_kind == last["unit_kind"])
    )
    for row in rows:
        if row["id"] in ids:
            row["state"] = "unlogged" if body.action == "clear" else "completed"
    return d.RangePreviewResult(
        session_id=session_id,
        revision=session["revision"],
        affected_unit_ids=ids,
        progress_after=s.summarize_units(title, last["unit_kind"], rows),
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


async def history(db: AsyncSession, query: d.ActivityQuery) -> Page[d.ActivityEvent]:
    stmt = (
        select(
            *events.c,
            sessions.c.entry_id,
            sessions.c.session_number,
            sessions.c.revision.label("session_revision"),
            units.c.display_label,
            units.c.unit_kind,
            projections.c.latest_event_id,
            projections.c.completion_event_id,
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
    zone = await db.scalar(select(profiles.c.time_zone))
    day = func.coalesce(
        events.c.occurred_on, func.date(func.timezone(zone or "UTC", events.c.occurred_at))
    )
    stmt = stmt.add_columns(day.label("local_date"))
    if query.medium:
        stmt = stmt.where(titles.c.medium == query.medium)
    if query.title_id:
        stmt = stmt.where(events.c.title_id == query.title_id)
    if query.session_id:
        stmt = stmt.where(events.c.session_id == query.session_id)
    if query.action:
        stmt = stmt.where(events.c.action == query.action)
    if query.unknown_date:
        stmt = stmt.where(day.is_(None))
    if query.from_date:
        stmt = stmt.where(day >= query.from_date)
    if query.to_date:
        stmt = stmt.where(day <= query.to_date)
    if query.cursor:
        try:
            prefix, instant, event_id = query.cursor.split("|")
            timestamp = datetime.fromisoformat(instant)
            if prefix != "event" or timestamp.tzinfo is None:
                raise ValueError
            stmt = stmt.where(
                tuple_(events.c.recorded_at, events.c.id) < (timestamp, UUID(event_id))
            )
        except (ValueError, TypeError):
            raise s.invalid("Invalid history cursor.") from None
    found = await s.rows(
        db, stmt.order_by(events.c.recorded_at.desc(), events.c.id.desc()).limit(query.limit + 1)
    )
    found, more = found[: query.limit], len(found) > query.limit
    cursor = f"event|{found[-1]['recorded_at'].isoformat()}|{found[-1]['id']}" if more else None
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
            correction_eligible=row["completion_event_id"] == row["id"]
            and row["archived_at"] is None,
            effective=row["latest_event_id"] == row["id"]
            or row["completion_event_id"] == row["id"],
            operation_id=row["operation_id"],
            session_number=row["session_number"],
            session_revision=row["session_revision"],
            personal_note=row["personal_note"],
            local_date=row["local_date"],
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
    recent = await history(db, d.ActivityQuery(limit=20))
    completed_sessions = await db.scalar(
        select(func.count())
        .select_from(sessions.join(titles, titles.c.id == sessions.c.title_id))
        .where(sessions.c.status == "completed", titles.c.metadata_state != "fixture")
    )
    historical_completed_titles = await db.scalar(
        select(func.count(func.distinct(sessions.c.title_id)))
        .select_from(sessions.join(titles, titles.c.id == sessions.c.title_id))
        .where(sessions.c.status == "completed", titles.c.metadata_state != "fixture")
    )
    return d.Dashboard(
        **counts,
        historical_completed_titles=historical_completed_titles or 0,
        completed_sessions=completed_sessions or 0,
        watching=watching,
        reading=reading,
        continue_items=items,
        recent_activity=recent.items,
    )
