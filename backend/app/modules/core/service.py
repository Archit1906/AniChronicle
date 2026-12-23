"""Account-scoped Phase 5 service transactions and read models."""

import json
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, TypeVar
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ValidationError
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import (
    ConflictDetails,
    OperationReceipt,
    Page,
    PageQuery,
    RetryableCommand,
)
from app.contracts.foundation import Profile
from app.db.models import (
    collection_items,
    entry_tags,
    external_identifiers,
    genres,
    media_genres,
    profiles,
)
from app.db.models import library_entries as entries
from app.db.models import media_titles as titles
from app.db.models import media_units as units
from app.db.models import progress_events as events
from app.db.models import sync_operations as operations
from app.db.models import tracking_sessions as sessions
from app.db.models import unit_progress as projections
from app.db.session import owned_transaction
from app.modules.auth.verification import BoundaryError

Row = dict[str, Any]
T = TypeVar("T", bound=BaseModel)
MAX_MANUAL_TOTAL = 2000


class RevisionConflict(BoundaryError):
    def __init__(self, resource: str, expected: int, actual: int) -> None:
        super().__init__(409, "REVISION_CONFLICT", "This record changed. Refresh and review.")
        self.details = ConflictDetails(
            resource_type=resource,
            expected_revision=expected,
            current_revision=actual,
            retry_mode="review",
        )


def unavailable() -> BoundaryError:
    return BoundaryError(404, "NOT_FOUND", "Requested resource is unavailable.")


def invalid(message: str) -> BoundaryError:
    return BoundaryError(422, "INVALID_REQUEST", message)


def conflict(code: str, message: str) -> BoundaryError:
    return BoundaryError(409, code, message)


def now() -> datetime:
    return datetime.now(UTC)


async def one(db: AsyncSession, statement: Any) -> Row | None:
    row = (await db.execute(statement)).mappings().one_or_none()
    return dict(row) if row is not None else None


async def rows(db: AsyncSession, statement: Any) -> list[Row]:
    return [dict(row) for row in (await db.execute(statement)).mappings()]


@asynccontextmanager
async def account(subject: UUID, *, write: bool = False) -> AsyncIterator[AsyncSession]:
    try:
        async with owned_transaction(subject) as db:
            statement = select(profiles).where(profiles.c.user_id == subject)
            if write:
                # One owner row serializes commands and their receipts, including commands
                # that create a new resource. Independent accounts never share this lock.
                statement = statement.with_for_update()
            profile = await one(db, statement)
            if profile is None:
                raise conflict("BOOTSTRAP_REQUIRED", "Create your profile to continue.")
            if profile["account_state"] != "active":
                raise BoundaryError(403, "ACCOUNT_UNAVAILABLE", "This account is unavailable.")
            yield db
    except SQLAlchemyError:
        raise BoundaryError(
            503, "SERVICE_UNAVAILABLE", "Database operation is unavailable."
        ) from None


def revision(row: Row, expected: int, resource: str) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(resource, expected, row["revision"])


async def command(
    db: AsyncSession,
    subject: UUID,
    identity: str,
    payload: RetryableCommand,
    response_model: type[T],
    apply: Callable[[], Awaitable[T]],
) -> T:
    canonical = json.dumps(
        {"command": identity, "payload": payload.model_dump(mode="json", exclude_unset=True)},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    fingerprint = sha256(canonical).hexdigest()
    previous = await one(
        db,
        select(operations).where(
            operations.c.user_id == subject, operations.c.operation_id == payload.operation_id
        ),
    )
    if previous:
        if previous["request_fingerprint"] != fingerprint:
            raise conflict("OPERATION_ID_REUSED", "This operation ID belongs to another request.")
        if previous["safe_response"] is None:
            raise conflict("OPERATION_PENDING", "Operation has no committed result.")
        return response_model.model_validate(previous["safe_response"])
    await db.execute(
        insert(operations).values(
            user_id=subject,
            operation_id=payload.operation_id,
            operation_kind=identity.split(":")[0],
            request_fingerprint=fingerprint,
        )
    )
    result = await apply()
    await db.execute(
        update(operations)
        .where(operations.c.user_id == subject, operations.c.operation_id == payload.operation_id)
        .values(result_status="committed", safe_response=result.model_dump(mode="json"))
    )
    return result


def receipt(payload: RetryableCommand, rev: int, changed: bool = True) -> OperationReceipt:
    return OperationReceipt(
        operation_id=payload.operation_id,
        revision=rev,
        outcome="applied" if changed else "no_change",
    )


def cursor_offset(query: PageQuery) -> int:
    if query.cursor is None:
        return 0
    if not query.cursor.startswith("offset:"):
        raise invalid("Invalid pagination cursor.")
    digits = query.cursor[7:]
    if not digits.isascii() or not digits.isdecimal() or len(digits) > 6:
        raise invalid("Invalid pagination cursor.")
    return int(digits)


async def page_rows(db: AsyncSession, stmt: Any, query: PageQuery) -> tuple[list[Row], str | None]:
    offset = cursor_offset(query)
    result = await rows(db, stmt.offset(offset).limit(query.limit + 1))
    return result[: query.limit], f"offset:{offset + query.limit}" if len(
        result
    ) > query.limit else None


async def title_row(db: AsyncSession, title_id: UUID) -> Row:
    row = await one(
        db, select(titles).where(titles.c.id == title_id, titles.c.metadata_state != "fixture")
    )
    if row is None:
        raise unavailable()
    return row


async def title_view(db: AsyncSession, row: Row) -> d.TitleDetail:
    tags = list(row["manual_genres"])
    if row["owner_user_id"] is None:
        tags = list(
            (
                await db.execute(
                    select(genres.c.display_name)
                    .join(media_genres, genres.c.id == media_genres.c.genre_id)
                    .where(media_genres.c.title_id == row["id"])
                    .order_by(genres.c.display_name)
                )
            ).scalars()
        )
    source_rows = await rows(
        db,
        select(external_identifiers)
        .where(
            external_identifiers.c.title_id == row["id"],
            external_identifiers.c.provider == "wikidata",
        )
        .limit(20),
    )
    origins = [
        d.SourceReference(
            provider="wikidata",
            source_type=item["source_type"],
            source_id=item["source_id"],
            attribution=item["attribution"] or "Wikidata",
            source_url=item["provenance_ref"],
        )
        for item in source_rows
        if item["source_type"] in ("anime", "manga", "manhwa", "manhua")
    ]
    source_attribution = origins[0].attribution if origins else None
    rating = None
    if (
        len(origins) == 1
        and row["source_rating"] is not None
        and row["source_rating_scale"] is not None
        and 0 <= row["source_rating"] <= row["source_rating_scale"]
        and row["source_rating_scale"] > 0
    ):
        rating = d.CommunityRating(
            value=float(row["source_rating"]), scale=float(row["source_rating_scale"])
        )
    return d.TitleDetail(
        title_id=row["id"],
        display_title=row["display_title"],
        original_title=row["original_title"],
        aliases=row["aliases"],
        medium=row["medium"],
        reading_type=row["reading_type"],
        format=row["format"],
        episode_total=row["episode_total"],
        chapter_total=row["chapter_total"],
        volume_total=row["volume_total"],
        release_status=row["release_status"] or "unknown",
        synopsis=row["synopsis"],
        start_date=row["start_date"],
        end_date=row["end_date"],
        metadata_state=row["metadata_state"],
        content_rating=row["content_rating"],
        last_refreshed_at=row["source_updated_at"],
        cover_url=None,
        source_attribution=source_attribution,
        community_rating=rating,
        genres=tags,
        origins=origins,
        revision=row["revision"],
    )


def search_condition(query: str):
    # Escape wildcard characters so ordinary user-entered titles remain literal.
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    term = f"%{escaped}%"
    return or_(
        titles.c.display_title.ilike(term, escape="\\"),
        titles.c.original_title.ilike(term, escape="\\"),
        func.array_to_string(titles.c.aliases, " ").ilike(term, escape="\\"),
    )


async def search(db: AsyncSession, query: d.CatalogueQuery) -> Page[d.TitleSummary]:
    stmt = select(titles).where(titles.c.metadata_state != "fixture")
    if query.query:
        stmt = stmt.where(search_condition(query.query.strip()))
    if query.medium:
        stmt = stmt.where(titles.c.medium == query.medium)
    if query.reading_type:
        stmt = stmt.where(titles.c.reading_type == query.reading_type)
    stmt = stmt.order_by(
        titles.c.start_date.desc().nulls_last()
        if query.sort == "release_date"
        else func.lower(titles.c.display_title),
        titles.c.id,
    )
    found, cursor = await page_rows(db, stmt, query)
    return Page[d.TitleSummary](
        items=[await title_view(db, row) for row in found],
        next_cursor=cursor,
        has_more=cursor is not None,
    )


def validate_media(data: dict[str, Any]) -> None:
    try:
        d.MediaData.model_validate({name: data.get(name) for name in d.MediaData.model_fields})
    except ValidationError:
        raise invalid("Media type, totals or dates are inconsistent.") from None
    for key in ("episode_total", "chapter_total", "volume_total"):
        if data.get(key) is not None and data[key] > MAX_MANUAL_TOTAL:
            raise invalid(f"Manual totals are limited to {MAX_MANUAL_TOTAL} per kind.")


def main_kind(title: Row) -> d.UnitKind:
    return "episode" if title["medium"] == "anime" else "chapter"


def expected_total(title: Row, kind: str) -> int | None:
    return title[f"{kind}_total"]


def normalized_unit_key(label: str) -> str:
    key = label.strip().casefold()
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", key):
        whole, _, fraction = key.partition(".")
        whole = whole.lstrip("0") or "0"
        fraction = fraction.rstrip("0")
        return f"{whole}.{fraction}" if fraction else whole
    return key


def manual_unit_number(unit: Row) -> int | None:
    key = normalized_unit_key(unit["unit_key"])
    return int(key) if key.isascii() and key.isdecimal() and len(key) <= 9 else None


def numeric_order(key: str) -> int | None:
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,3})?", key):
        return None
    whole, _, fraction = key.partition(".")
    return int(whole) * 1000 + int(fraction.ljust(3, "0") or "0")


def unit_order(unit: Row) -> int:
    if unit["source"] == "manual" and not unit["is_extra"]:
        numeric = numeric_order(normalized_unit_key(unit["unit_key"]))
        if numeric is not None:
            return numeric
    return unit["order_key"]


def within_known_total(title: Row, unit: Row) -> bool:
    total = expected_total(title, unit["unit_kind"])
    if total is None or title["metadata_state"] != "manual" or unit["is_extra"]:
        return True
    number = manual_unit_number(unit)
    return number is not None and 1 <= number <= total


async def ensure_ordered_units(db: AsyncSession, subject: UUID, title: Row) -> None:
    if title["owner_user_id"] != subject:
        return
    # A newly declared total creates missing numbered units, preserving all earlier UUIDs.
    for kind in ("episode", "chapter", "volume"):
        total = expected_total(title, kind)
        if total is None or total > MAX_MANUAL_TOTAL:
            continue
        existing = await rows(
            db, select(units).where(units.c.title_id == title["id"], units.c.unit_kind == kind)
        )
        keys = {normalized_unit_key(unit["unit_key"]) for unit in existing}
        for unit in existing:
            order = unit_order(unit)
            if order != unit["order_key"]:
                await db.execute(
                    update(units).where(units.c.id == unit["id"]).values(order_key=order)
                )
        additions = [
            {
                "id": uuid4(),
                "title_id": title["id"],
                "owner_user_id": subject,
                "unit_kind": kind,
                "unit_key": str(n),
                "display_label": str(n),
                "order_key": n * 1000,
                "source": "manual",
            }
            for n in range(1, total + 1)
            if str(n) not in keys
        ]
        if additions:
            await db.execute(insert(units), additions)


async def latest_session(db: AsyncSession, entry_id: UUID) -> Row | None:
    return await one(
        db,
        select(sessions)
        .where(sessions.c.entry_id == entry_id)
        .order_by(sessions.c.session_number.desc())
        .limit(1),
    )


async def entry_row(db: AsyncSession, entry_id: UUID, *, allow_archived: bool = False) -> Row:
    stmt = (
        select(entries)
        .join(titles, titles.c.id == entries.c.title_id)
        .where(entries.c.id == entry_id, titles.c.metadata_state != "fixture")
        .with_only_columns(*entries.c)
    )
    if not allow_archived:
        stmt = stmt.where(entries.c.archived_at.is_(None))
    row = await one(db, stmt)
    if row is None:
        raise unavailable()
    return row


async def session_row(db: AsyncSession, session_id: UUID) -> Row:
    row = await one(db, select(sessions).where(sessions.c.id == session_id))
    if row is None:
        raise unavailable()
    await entry_row(db, row["entry_id"])
    return row


def unit_view(row: Row) -> d.Unit:
    return d.Unit(
        unit_id=row["id"],
        unit_kind=row["unit_kind"],
        unit_key=row["unit_key"],
        display_label=row["display_label"],
        order_key=unit_order(row),
        is_extra=row["is_extra"],
        runtime_seconds=row["runtime_seconds"],
        state=row.get("state") or "unlogged",
        unit_class=row["unit_class"],
        edition=row["edition"],
        private=row["owner_user_id"] is not None,
        revision=row["revision"],
        completion_event_id=row.get("completion_event_id"),
        completed_at=row.get("completed_at"),
        completed_on=row.get("completed_on"),
        completion_precision=row.get("completion_precision"),
        personal_note=row.get("personal_note"),
    )


def unit_statement(title_id: UUID, session_id: UUID | None):
    completion = events.alias("completion")
    return (
        select(
            *units.c,
            projections.c.state,
            projections.c.completion_event_id,
            completion.c.occurred_at.label("completed_at"),
            completion.c.occurred_on.label("completed_on"),
            completion.c.time_precision.label("completion_precision"),
            completion.c.personal_note,
        )
        .outerjoin(
            projections,
            and_(projections.c.unit_id == units.c.id, projections.c.session_id == session_id),
        )
        .outerjoin(completion, completion.c.id == projections.c.completion_event_id)
        .where(units.c.title_id == title_id)
    )


async def summary(
    db: AsyncSession, title: Row, session: Row | None, kind: d.UnitKind | None = None
) -> d.ProgressSummary:
    kind = kind or main_kind(title)
    session_id = session["id"] if session else None
    stmt = unit_statement(title["id"], session_id).where(units.c.unit_kind == kind)
    data = await rows(db, stmt.order_by(units.c.order_key, units.c.id))
    return summarize_units(title, kind, data)


def summarize_units(title: Row, kind: d.UnitKind, data: list[Row]) -> d.ProgressSummary:
    total = expected_total(title, kind)
    data.sort(key=lambda row: (unit_order(row), row["id"]))
    completed = [row for row in data if row["state"] == "completed" and not row["is_extra"]]
    canonical = len(completed)
    extras = sum(row["state"] == "completed" and row["is_extra"] for row in data)
    skipped = sum(row["state"] == "skipped" for row in data)
    eligible = [row for row in data if not row["is_extra"] and within_known_total(title, row)]
    mismatch = total is not None and any(not within_known_total(title, row) for row in completed)
    if total is not None and title["metadata_state"] == "manual":
        # A finite total implies a numbered sequence. Duplicate legacy labels or an
        # extra colliding with a numbered unit prevent an accurate percentage.
        mismatch = (
            mismatch
            or len(eligible) != total
            or len({manual_unit_number(row) for row in eligible}) != total
        )
    mismatch = mismatch or (total is not None and canonical > total)
    next_unit = next(
        (row for row in eligible if row["state"] not in ("completed", "skipped")), None
    )
    return d.ProgressSummary(
        unit_kind=kind,
        completed_canonical=canonical,
        completed_extras=extras,
        skipped=skipped,
        expected_total=total,
        percentage=canonical * 100 / total if total and not mismatch else None,
        resume_unit=unit_view(next_unit) if next_unit else None,
        last_completed_label=completed[-1]["display_label"] if completed else None,
        completion_suggested=bool(total and not mismatch and canonical == total),
        metadata_mismatch=mismatch,
    )


async def entry_view(db: AsyncSession, row: Row) -> d.LibraryEntry:
    title = await title_row(db, row["title_id"])
    session = await latest_session(db, row["id"])
    return d.LibraryEntry(
        entry_id=row["id"],
        title=await title_view(db, title),
        status=row["status"],
        rating=float(row["rating"]) if row["rating"] is not None else None,
        favorite=row["favorite"],
        tag_ids=list(
            (
                await db.execute(
                    select(entry_tags.c.tag_id)
                    .where(entry_tags.c.entry_id == row["id"])
                    .order_by(entry_tags.c.tag_id)
                )
            ).scalars()
        ),
        private_notes=row["private_notes"],
        started_on=row["started_on"],
        finished_on=row["finished_on"],
        revision=row["revision"],
        updated_at=row["updated_at"],
        progress=await summary(db, title, session),
        volume_progress=await summary(db, title, session, "volume")
        if title["medium"] == "reading"
        else None,
    )


async def session_view(db: AsyncSession, row: Row) -> d.Session:
    title = await title_row(db, row["title_id"])
    return d.Session(
        session_id=row["id"],
        entry_id=row["entry_id"],
        session_number=row["session_number"],
        status=row["status"],
        revision=row["revision"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        started_on=row["started_on"],
        completed_on=row["completed_on"],
        progress=await summary(db, title, row),
        volume_progress=await summary(db, title, row, "volume")
        if title["medium"] == "reading"
        else None,
    )


async def touch_entry(db: AsyncSession, entry: Row, **values: Any) -> Row:
    return dict(
        (
            await db.execute(
                update(entries)
                .where(entries.c.id == entry["id"])
                .values(**values, revision=entry["revision"] + 1, updated_at=now())
                .returning(entries)
            )
        )
        .mappings()
        .one()
    )


async def touch_session(db: AsyncSession, session: Row, **values: Any) -> Row:
    return dict(
        (
            await db.execute(
                update(sessions)
                .where(sessions.c.id == session["id"])
                .values(**values, revision=session["revision"] + 1, updated_at=now())
                .returning(sessions)
            )
        )
        .mappings()
        .one()
    )


async def new_session(
    db: AsyncSession, subject: UUID, entry: Row, prior: Row | None, status: str = "active"
) -> Row:
    return dict(
        (
            await db.execute(
                insert(sessions)
                .values(
                    user_id=subject,
                    entry_id=entry["id"],
                    title_id=entry["title_id"],
                    session_number=prior["session_number"] + 1 if prior else 1,
                    status=status,
                    started_at=now() if status == "active" else None,
                    completion_recorded_at=now() if status == "completed" else None,
                )
                .returning(sessions)
            )
        )
        .mappings()
        .one()
    )


async def transition(db: AsyncSession, subject: UUID, entry: Row, status: str) -> None:
    session = await latest_session(db, entry["id"])
    if status == "active":
        if session is None:
            await new_session(db, subject, entry, None)
        elif session["status"] == "completed":
            raise conflict(
                "START_SESSION_REQUIRED", "Start a new viewing or reading pass explicitly."
            )
        elif session["status"] != "active":
            await touch_session(
                db, session, status="active", started_at=session["started_at"] or now()
            )
    elif status == "completed" and session is None:
        await new_session(db, subject, entry, None, status="completed")
    elif session and (
        session["status"] in ("active", "paused")
        or (status == "completed" and session["status"] == "abandoned")
    ):
        if status == "completed":
            await touch_session(
                db, session, status="completed", completed_at=now(), completion_recorded_at=now()
            )
        else:
            await touch_session(
                db, session, status="paused" if status == "on_hold" else "abandoned"
            )


async def add_entry(db: AsyncSession, subject: UUID, title: Row, status: str) -> tuple[Row, bool]:
    existing = await one(
        db, select(entries).where(entries.c.user_id == subject, entries.c.title_id == title["id"])
    )
    if existing and existing["archived_at"] is None:
        return existing, False
    if existing:
        # A library removal is an archive; re-adding does not erase its history.
        restored_status = existing["status"] if existing["status"] == "completed" else status
        row = await touch_entry(db, existing, archived_at=None, status=restored_status)
    else:
        row = dict(
            (
                await db.execute(
                    insert(entries)
                    .values(user_id=subject, title_id=title["id"], status=status)
                    .returning(entries)
                )
            )
            .mappings()
            .one()
        )
    if row["status"] in ("active", "completed"):
        await transition(db, subject, row, row["status"])
    return row, True


async def create_manual(db: AsyncSession, subject: UUID, payload: d.ManualCreate) -> d.ManualResult:
    validate_media(payload.model_dump())
    data = payload.model_dump(
        exclude={"operation_id", "add_to_library", "initial_status", "genres"}
    )
    row = dict(
        (
            await db.execute(
                insert(titles)
                .values(
                    **data,
                    owner_user_id=subject,
                    metadata_state="manual",
                    manual_genres=payload.genres,
                )
                .returning(titles)
            )
        )
        .mappings()
        .one()
    )
    await ensure_ordered_units(db, subject, row)
    entry = None
    if payload.add_to_library:
        added, _ = await add_entry(db, subject, row, payload.initial_status)
        entry = await entry_view(db, added)
    return d.ManualResult(
        title=await title_view(db, row),
        library_entry=entry,
        receipt=receipt(payload, row["revision"]),
    )


async def patch_manual(
    db: AsyncSession, subject: UUID, title_id: UUID, payload: d.ManualPatch
) -> d.ManualResult:
    row = await title_row(db, title_id)
    if row["owner_user_id"] != subject or row["metadata_state"] != "manual":
        raise unavailable()
    revision(row, payload.expected_revision, "media_title")
    data = payload.model_dump(exclude_unset=True, exclude={"operation_id", "expected_revision"})
    if "genres" in data:
        data["manual_genres"] = data.pop("genres") or []
    if "aliases" in data:
        data["aliases"] = data["aliases"] or []
    validate_media({**row, **data})
    updated = dict(
        (
            await db.execute(
                update(titles)
                .where(titles.c.id == title_id)
                .values(**data, revision=row["revision"] + 1, updated_at=now())
                .returning(titles)
            )
        )
        .mappings()
        .one()
    )
    await ensure_ordered_units(db, subject, updated)
    existing = await one(
        db, select(entries).where(entries.c.title_id == title_id, entries.c.archived_at.is_(None))
    )
    if existing:
        existing = await touch_entry(db, existing)
        session = await latest_session(db, existing["id"])
        if session:
            await touch_session(db, session)
    return d.ManualResult(
        title=await title_view(db, updated),
        library_entry=await entry_view(db, existing) if existing else None,
        receipt=receipt(payload, updated["revision"]),
    )


async def library(db: AsyncSession, query: d.LibraryQuery) -> Page[d.LibraryEntry]:
    stmt = (
        select(*entries.c)
        .join(titles, titles.c.id == entries.c.title_id)
        .where(entries.c.archived_at.is_(None), titles.c.metadata_state != "fixture")
    )
    if query.status:
        stmt = stmt.where(entries.c.status == query.status)
    if query.favorite is not None:
        stmt = stmt.where(entries.c.favorite == query.favorite)
    if query.tag_id:
        stmt = stmt.where(
            select(entry_tags.c.entry_id)
            .where(entry_tags.c.entry_id == entries.c.id, entry_tags.c.tag_id == query.tag_id)
            .exists()
        )
    if query.collection_id:
        stmt = stmt.where(
            select(collection_items.c.entry_id)
            .where(
                collection_items.c.entry_id == entries.c.id,
                collection_items.c.collection_id == query.collection_id,
            )
            .exists()
        )
    if query.medium:
        stmt = stmt.where(titles.c.medium == query.medium)
    if query.reading_type:
        stmt = stmt.where(titles.c.reading_type == query.reading_type)
    if query.query:
        stmt = stmt.where(search_condition(query.query.strip()))
    if query.genre:
        stmt = stmt.where(
            or_(
                titles.c.manual_genres.any(query.genre),
                select(media_genres.c.title_id)
                .join(genres, genres.c.id == media_genres.c.genre_id)
                .where(media_genres.c.title_id == titles.c.id, genres.c.display_name == query.genre)
                .exists(),
            )
        )
    sort = {
        "title": func.lower(titles.c.display_title),
        "updated_at": entries.c.updated_at.desc(),
        "rating": entries.c.rating.desc().nulls_last(),
    }[query.sort]
    found, cursor = await page_rows(db, stmt.order_by(sort, entries.c.id), query)
    return Page[d.LibraryEntry](
        items=[await entry_view(db, row) for row in found],
        next_cursor=cursor,
        has_more=cursor is not None,
    )


async def patch_entry(
    db: AsyncSession, subject: UUID, entry_id: UUID, payload: d.LibraryPatch
) -> d.LibraryResult:
    row = await entry_row(db, entry_id)
    revision(row, payload.expected_revision, "library_entry")
    changes = payload.model_dump(exclude_unset=True, exclude={"operation_id", "expected_revision"})
    for field in ("status", "favorite"):
        if field in changes and changes[field] is None:
            raise invalid("Status and favorite cannot be null.")
    merged = {**row, **changes}
    if (
        merged["started_on"]
        and merged["finished_on"]
        and merged["started_on"] > merged["finished_on"]
    ):
        raise invalid("Finish date must not precede start date.")
    if changes.get("status") and changes["status"] != row["status"]:
        await transition(db, subject, row, changes["status"])
    changes = {key: value for key, value in changes.items() if row[key] != value}
    updated = await touch_entry(db, row, **changes) if changes else row
    return d.LibraryResult(
        entry=await entry_view(db, updated),
        receipt=receipt(payload, updated["revision"], bool(changes)),
    )


async def patch_profile(db: AsyncSession, subject: UUID, payload: d.PreferencesPatch) -> Profile:
    row = await one(db, select(profiles).where(profiles.c.user_id == subject))
    assert row is not None
    revision(row, payload.expected_revision, "profile")
    values = payload.model_dump(exclude_unset=True, exclude={"operation_id", "expected_revision"})
    for field in ("display_name", "time_zone", "theme"):
        if field in values and values[field] is None:
            raise invalid("Required profile fields cannot be null.")
    if "time_zone" in values:
        try:
            ZoneInfo(values["time_zone"])
        except (ZoneInfoNotFoundError, ValueError):
            raise invalid("Choose a valid IANA time zone.") from None
    preferences = dict(row["preferences"])
    for key in (
        "spoiler_protection",
        "mature_filter",
        "title_language",
        "reduced_motion",
        "preferred_media",
        "favorite_genres",
    ):
        if key in values:
            value = values.pop(key)
            if value is None:
                preferences.pop(key, None)
            else:
                preferences[key] = value
    if preferences != row["preferences"]:
        values["preferences"] = preferences
    if not values:
        return Profile.model_validate(row)
    updated = (
        (
            await db.execute(
                update(profiles)
                .where(profiles.c.user_id == subject)
                .values(**values, revision=row["revision"] + 1, updated_at=now())
                .returning(profiles)
            )
        )
        .mappings()
        .one()
    )
    return Profile.model_validate(dict(updated))
