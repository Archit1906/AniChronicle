"""Private unit extension and correction, preserving original unit identities."""

from hashlib import sha256
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.db.models import library_entries as entries
from app.db.models import media_units as units
from app.db.models import tracking_sessions as sessions

from . import service as s


async def owned_entry(db: AsyncSession, title_id: UUID) -> s.Row:
    entry = await s.one(
        db, select(entries).where(entries.c.title_id == title_id, entries.c.archived_at.is_(None))
    )
    if entry is None:
        raise s.unavailable()
    return entry


async def invalidate(db: AsyncSession, entry: s.Row) -> None:
    await s.touch_entry(db, entry)
    await db.execute(
        update(sessions)
        .where(sessions.c.entry_id == entry["id"])
        .values(revision=sessions.c.revision + 1, updated_at=s.now())
    )


def identity(label: str, edition: str | None) -> str:
    key = s.normalized_unit_key(label)
    if edition:
        # A separate namespace prevents edition labels from colliding with ordinary units.
        return "edition:" + sha256((edition.casefold() + "\0" + key).encode()).hexdigest()
    return key


async def create(db: AsyncSession, subject: UUID, title_id: UUID, body: d.UnitCreate) -> d.Unit:
    title = await s.title_row(db, title_id)
    entry = await owned_entry(db, title_id)
    s.revision(entry, body.expected_revision, "library_entry")
    if (title["medium"] == "anime") != (body.unit_kind == "episode"):
        raise s.invalid("Unit kind does not belong to this title.")
    if body.unit_class == "ova" and body.unit_kind != "episode":
        raise s.invalid("OVAs belong to anime.")
    if body.edition and not body.is_extra:
        raise s.invalid(
            "Edition-specific units must be tracked separately from the canonical count."
        )
    key = identity(body.unit_key, body.edition)
    existing = await s.rows(
        db, select(units).where(units.c.title_id == title_id, units.c.unit_kind == body.unit_kind)
    )
    if any(
        identity(item["display_label"], item["edition"])
        == identity(body.display_label, body.edition)
        or item["unit_key"] in (key, s.normalized_unit_key(body.unit_key))
        and item["edition"] == body.edition
        for item in existing
    ):
        raise s.conflict("UNIT_EXISTS", "A matching unit already exists. Select or edit that unit.")
    candidate = {"unit_key": key, "unit_kind": body.unit_kind, "is_extra": body.is_extra}
    if not s.within_known_total(title, candidate):
        raise s.invalid("Add this as an extra or correct the declared canonical total first.")
    row = await s.one(
        db,
        insert(units)
        .values(
            title_id=title_id,
            owner_user_id=subject,
            unit_kind=body.unit_kind,
            unit_key=key,
            display_label=body.display_label,
            order_key=body.order_key,
            is_extra=body.is_extra,
            source="private",
            edition=body.edition,
            unit_class=body.unit_class,
        )
        .returning(units),
    )
    assert row is not None
    await invalidate(db, entry)
    return s.unit_view(row)


async def patch(
    db: AsyncSession, subject: UUID, title_id: UUID, unit_id: UUID, body: d.UnitPatch
) -> d.Unit:
    await s.title_row(db, title_id)
    entry = await owned_entry(db, title_id)
    row = await s.one(
        db,
        select(units).where(
            units.c.id == unit_id, units.c.title_id == title_id, units.c.owner_user_id == subject
        ),
    )
    if row is None:
        raise s.unavailable()
    s.revision(row, body.expected_revision, "media_unit")
    if body.unit_class == "ova" and row["unit_kind"] != "episode":
        raise s.invalid("OVAs belong to anime.")
    others = await s.rows(
        db,
        select(units).where(
            units.c.title_id == title_id,
            units.c.unit_kind == row["unit_kind"],
            units.c.id != unit_id,
        ),
    )
    if any(
        identity(other["display_label"], other["edition"])
        == identity(body.display_label, row["edition"])
        for other in others
    ):
        raise s.conflict("UNIT_EXISTS", "A matching unit already exists.")
    updated = await s.one(
        db,
        update(units)
        .where(units.c.id == unit_id)
        .values(
            display_label=body.display_label,
            order_key=body.order_key,
            source="private",
            unit_class=body.unit_class,
            revision=row["revision"] + 1,
            updated_at=s.now(),
        )
        .returning(units),
    )
    assert updated is not None
    await invalidate(db, entry)
    return s.unit_view(updated)
