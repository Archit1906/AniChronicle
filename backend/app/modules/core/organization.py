"""Owner-scoped library organization, with atomic membership and bulk commands."""

import unicodedata
from typing import Any
from uuid import UUID

from sqlalchemy import Table, delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import OperationReceipt, Page, PageQuery, RevisionCommand
from app.db.models import collection_items, collections, entry_tags, tags
from app.db.models import library_entries as entries

from . import service as s


def normalize(name: str) -> str:
    value = " ".join(unicodedata.normalize("NFKC", name).casefold().split())
    if not value or len(value) > 400:
        raise s.invalid("Choose a valid name.")
    return value


async def owned(db: AsyncSession, table: Table, identifier: UUID) -> s.Row:
    row = await s.one(db, select(table).where(table.c.id == identifier))
    if row is None:
        raise s.unavailable()
    return row


async def name_available(
    db: AsyncSession, table: Table, name: str, exclude: UUID | None = None
) -> str:
    key = normalize(name)
    stmt = select(table.c.id).where(table.c.normalized_name == key)
    if exclude:
        stmt = stmt.where(table.c.id != exclude)
    if await db.scalar(stmt):
        raise s.conflict("NAME_EXISTS", "A private item with this name already exists.")
    return key


async def touch(db: AsyncSession, table: Table, row: s.Row, **fields) -> s.Row:
    result = await s.one(
        db,
        update(table)
        .where(table.c.id == row["id"])
        .values(revision=row["revision"] + 1, updated_at=s.now(), **fields)
        .returning(table),
    )
    assert result is not None
    return result


async def collection_members(db: AsyncSession, id: UUID) -> list[UUID]:
    return list(
        (
            await db.execute(
                select(collection_items.c.entry_id)
                .join(entries, entries.c.id == collection_items.c.entry_id)
                .where(collection_items.c.collection_id == id, entries.c.archived_at.is_(None))
                .order_by(collection_items.c.entry_id)
            )
        ).scalars()
    )


async def collection_view(db: AsyncSession, row: s.Row) -> d.Collection:
    ids = await collection_members(db, row["id"])
    return d.Collection(
        collection_id=row["id"],
        name=row["name"],
        description=row["description"],
        revision=row["revision"],
        entry_ids=ids,
        entry_count=len(ids),
    )


async def list_collections(db: AsyncSession, query: PageQuery) -> Page[d.CollectionSummary]:
    found, cursor = await s.page_rows(
        db, select(collections).order_by(collections.c.normalized_name, collections.c.id), query
    )
    summaries = []
    for row in found:
        count = await db.scalar(
            select(func.count())
            .select_from(
                collection_items.join(entries, entries.c.id == collection_items.c.entry_id)
            )
            .where(collection_items.c.collection_id == row["id"], entries.c.archived_at.is_(None))
        )
        summaries.append(
            d.CollectionSummary(
                collection_id=row["id"],
                name=row["name"],
                description=row["description"],
                revision=row["revision"],
                entry_count=count or 0,
            )
        )
    return Page[d.CollectionSummary](
        items=summaries, next_cursor=cursor, has_more=cursor is not None
    )


async def create_collection(db: AsyncSession, user: UUID, body: d.CollectionCreate) -> d.Collection:
    key = await name_available(db, collections, body.name)
    row = await s.one(
        db,
        insert(collections)
        .values(user_id=user, name=body.name, normalized_name=key, description=body.description)
        .returning(collections),
    )
    assert row is not None
    return await collection_view(db, row)


async def patch_collection(db: AsyncSession, id: UUID, body: d.CollectionPatch) -> d.Collection:
    row = await owned(db, collections, id)
    s.revision(row, body.expected_revision, "collection")
    key = await name_available(db, collections, body.name, id)
    changes: dict[str, Any] = {"name": body.name, "normalized_name": key}
    if "description" in body.model_fields_set:
        changes["description"] = body.description
    if any(row[field] != value for field, value in changes.items()):
        row = await touch(db, collections, row, **changes)
    return await collection_view(db, row)


async def tag_view(db: AsyncSession, row: s.Row) -> d.Tag:
    count = await db.scalar(
        select(func.count())
        .select_from(entry_tags.join(entries, entries.c.id == entry_tags.c.entry_id))
        .where(entry_tags.c.tag_id == row["id"], entries.c.archived_at.is_(None))
    )
    return d.Tag(
        tag_id=row["id"], name=row["name"], revision=row["revision"], entry_count=count or 0
    )


async def list_tags(db: AsyncSession, query: PageQuery) -> Page[d.Tag]:
    found, cursor = await s.page_rows(
        db, select(tags).order_by(tags.c.normalized_name, tags.c.id), query
    )
    return Page[d.Tag](
        items=[await tag_view(db, row) for row in found],
        next_cursor=cursor,
        has_more=cursor is not None,
    )


async def create_tag(db: AsyncSession, user: UUID, body: d.NamedCreate) -> d.Tag:
    key = await name_available(db, tags, body.name)
    row = await s.one(
        db, insert(tags).values(user_id=user, name=body.name, normalized_name=key).returning(tags)
    )
    assert row is not None
    return await tag_view(db, row)


async def patch_tag(db: AsyncSession, id: UUID, body: d.NamedPatch) -> d.Tag:
    row = await owned(db, tags, id)
    s.revision(row, body.expected_revision, "tag")
    key = await name_available(db, tags, body.name, id)
    if row["name"] != body.name:
        row = await touch(db, tags, row, name=body.name, normalized_name=key)
    return await tag_view(db, row)


async def remove_named(
    db: AsyncSession, table: Table, identifier: UUID, body: RevisionCommand
) -> OperationReceipt:
    row = await owned(db, table, identifier)
    s.revision(row, body.expected_revision, "collection" if table is collections else "tag")
    membership = collection_items if table is collections else entry_tags
    parent = membership.c.collection_id if table is collections else membership.c.tag_id
    # Existing entries survive the cascade; invalidate any stale entry revisions.
    ids = select(membership.c.entry_id).where(parent == identifier)
    await db.execute(
        update(entries)
        .where(entries.c.id.in_(ids))
        .values(revision=entries.c.revision + 1, updated_at=s.now())
    )
    await db.execute(delete(table).where(table.c.id == identifier))
    return s.receipt(body, row["revision"] + 1)


async def bulk(db: AsyncSession, user: UUID, body: d.BulkLibraryCommand) -> d.BulkLibraryResult:
    # Lock is held by s.account. Resolve every row/revision before any changes.
    records = []
    for item in body.entries:
        row = await s.entry_row(db, item.entry_id)
        s.revision(row, item.expected_revision, "library_entry")
        records.append(row)
    target = None
    target_table = None
    if body.target_id:
        target_table = collections if body.action.endswith("collection") else tags
        target = await owned(db, target_table, body.target_id)
        assert body.target_revision is not None
        s.revision(
            target, body.target_revision, "collection" if target_table is collections else "tag"
        )
    changed = 0
    for row in records:
        if body.action in ("status", "favorite"):
            fields = (
                {"status": body.status} if body.action == "status" else {"favorite": body.favorite}
            )
            result = await s.patch_entry(
                db,
                user,
                row["id"],
                d.LibraryPatch(
                    operation_id=body.operation_id, expected_revision=row["revision"], **fields
                ),
            )
            if result.receipt.outcome == "applied":
                changed += 1
            continue
        assert target is not None and target_table is not None
        membership = collection_items if target_table is collections else entry_tags
        field = "collection_id" if target_table is collections else "tag_id"
        statement: Any
        if body.action in ("add_collection", "apply_tag"):
            statement = (
                pg_insert(membership)
                .values(user_id=user, entry_id=row["id"], **{field: target["id"]})
                .on_conflict_do_nothing()
                .returning(membership.c.entry_id)
            )
        else:
            statement = (
                delete(membership)
                .where(membership.c.entry_id == row["id"], membership.c[field] == target["id"])
                .returning(membership.c.entry_id)
            )
        if await db.scalar(statement):
            changed += 1
            await s.touch_entry(db, row)
    if changed and target is not None and target_table is not None:
        await touch(db, target_table, target)
    return d.BulkLibraryResult(
        operation_id=body.operation_id, affected=changed, unchanged=len(records) - changed
    )
