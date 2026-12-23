"""Private manual calendar events; dates are explicit and never imply availability."""

from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import Page
from app.db.models import library_entries as entries
from app.db.models import media_titles as titles
from app.db.models import profiles, release_events

from . import organization as o
from . import service as s


async def view(db: AsyncSession, row: s.Row, zone: str) -> d.Release:
    date = row["scheduled_on"]
    if row["scheduled_at"]:
        date = row["scheduled_at"].astimezone(ZoneInfo(zone)).date()
    return d.Release(
        release_id=row["id"],
        title=await s.title_view(db, await s.title_row(db, row["title_id"])),
        unit_label=row["unit_label"],
        release_at=row["scheduled_at"],
        release_on=row["scheduled_on"],
        certainty=row["certainty"],
        release_state=row["release_state"],
        revision=row["revision"],
        local_date=date,
        previous_at=row["previous_at"],
        previous_on=row["previous_on"],
    )


async def timezone(db: AsyncSession) -> str:
    return await db.scalar(select(profiles.c.time_zone)) or "UTC"


async def list_releases(db: AsyncSession, query: d.ReleaseQuery) -> Page[d.Release]:
    zone = await timezone(db)
    day = func.coalesce(
        release_events.c.scheduled_on, func.date(func.timezone(zone, release_events.c.scheduled_at))
    )
    stmt = (
        select(release_events)
        .join(titles, titles.c.id == release_events.c.title_id)
        .where(titles.c.metadata_state != "fixture")
    )
    if query.medium:
        stmt = stmt.where(titles.c.medium == query.medium)
    if query.title_id:
        stmt = stmt.where(release_events.c.title_id == query.title_id)
    if query.tracked_only:
        stmt = stmt.where(
            select(entries.c.id)
            .where(entries.c.title_id == release_events.c.title_id, entries.c.archived_at.is_(None))
            .exists()
        )
    if query.from_date:
        stmt = stmt.where(
            or_(day >= query.from_date, day.is_(None))
            if query.include_unknown
            else day >= query.from_date
        )
    if query.to_date:
        stmt = stmt.where(
            or_(day <= query.to_date, day.is_(None))
            if query.include_unknown
            else day <= query.to_date
        )
    if not query.include_unknown:
        stmt = stmt.where(day.is_not(None))
    found, cursor = await s.page_rows(
        db, stmt.order_by(day.asc().nulls_last(), release_events.c.id), query
    )
    return Page[d.Release](
        items=[await view(db, row, zone) for row in found],
        next_cursor=cursor,
        has_more=cursor is not None,
    )


async def create(db: AsyncSession, user: UUID, body: d.ReleaseCreate) -> d.Release:
    await s.title_row(db, body.title_id)
    if body.release_state != "scheduled":
        raise s.invalid("Create a scheduled manual release first.")
    row = await s.one(
        db,
        insert(release_events)
        .values(
            user_id=user,
            title_id=body.title_id,
            unit_label=body.unit_label,
            scheduled_at=body.release_at,
            scheduled_on=body.release_on,
            certainty=body.certainty,
            release_state=body.release_state,
        )
        .returning(release_events),
    )
    assert row is not None
    return await view(db, row, await timezone(db))


async def patch(db: AsyncSession, id: UUID, body: d.ReleasePatch) -> d.Release:
    row = await o.owned(db, release_events, id)
    s.revision(row, body.expected_revision, "release")
    changed_date = (row["scheduled_at"], row["scheduled_on"]) != (body.release_at, body.release_on)
    state = body.release_state
    if changed_date and state != "cancelled" and (row["scheduled_at"] or row["scheduled_on"]):
        state = "rescheduled"
    fields = {
        "unit_label": body.unit_label,
        "scheduled_at": body.release_at,
        "scheduled_on": body.release_on,
        "certainty": body.certainty,
        "release_state": state,
    }
    if changed_date:
        fields["previous_at"] = row["scheduled_at"]
        fields["previous_on"] = row["scheduled_on"]
    if any(row[key] != value for key, value in fields.items()):
        row = await o.touch(db, release_events, row, **fields)
    return await view(db, row, await timezone(db))


async def metadata_status(db: AsyncSession, title_id: UUID) -> d.MetadataRefreshResult:
    title = await s.title_row(db, title_id)
    detail = await s.title_view(db, title)
    entry = await s.one(
        db, select(entries).where(entries.c.title_id == title_id, entries.c.archived_at.is_(None))
    )
    tracking = await s.entry_view(db, entry) if entry else None
    mismatch = bool(
        tracking
        and any(
            item and item.metadata_mismatch
            for item in (tracking.progress, tracking.volume_progress)
        )
    )
    fields = ["synopsis", "format", "start_date", "end_date", "content_rating"]
    fields += ["episode_total"] if detail.medium == "anime" else ["chapter_total", "volume_total"]
    return d.MetadataRefreshResult(
        status="manual_title" if detail.metadata_state == "manual" else "provider_disabled",
        title_id=title_id,
        last_refreshed_at=detail.last_refreshed_at,
        provenance=detail.origins,
        missing_fields=[field for field in fields if getattr(detail, field) is None],
        metadata_mismatch=mismatch,
    )
