"""Explicit, private franchise groups and manually asserted canonical links."""

from uuid import UUID

from sqlalchemy import delete, insert, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import draft as d
from app.contracts.common import Page, PageQuery, RevisionCommand
from app.db.models import franchise_titles, franchises, media_relations
from app.db.models import library_entries as entries
from app.db.models import media_titles as titles

from . import organization as o
from . import service as s


async def list_franchises(db: AsyncSession, query: PageQuery) -> Page[d.FranchiseSummary]:
    found, cursor = await s.page_rows(
        db, select(franchises).order_by(franchises.c.normalized_name, franchises.c.id), query
    )
    items = []
    for row in found:
        title_ids = list(
            (
                await db.execute(
                    select(franchise_titles.c.title_id)
                    .where(franchise_titles.c.franchise_id == row["id"])
                    .order_by(franchise_titles.c.title_id)
                )
            ).scalars()
        )
        items.append(
            d.FranchiseSummary(
                franchise_id=row["id"],
                name=row["name"],
                revision=row["revision"],
                title_count=len(title_ids),
                title_ids=title_ids,
            )
        )
    return Page[d.FranchiseSummary](items=items, next_cursor=cursor, has_more=cursor is not None)


async def view(db: AsyncSession, row: s.Row) -> d.Franchise:
    ids = await s.rows(
        db,
        select(titles)
        .join(franchise_titles, franchise_titles.c.title_id == titles.c.id)
        .where(franchise_titles.c.franchise_id == row["id"], titles.c.metadata_state != "fixture")
        .order_by(titles.c.display_title, titles.c.id),
    )
    found = await s.rows(
        db,
        select(media_relations)
        .where(media_relations.c.franchise_id == row["id"])
        .order_by(
            media_relations.c.from_title_id, media_relations.c.to_title_id, media_relations.c.id
        ),
    )
    tracking = []
    for title in ids:
        entry = await s.one(
            db,
            select(entries).where(
                entries.c.title_id == title["id"], entries.c.archived_at.is_(None)
            ),
        )
        if entry:
            record = await s.entry_view(db, entry)
            tracking.append(
                d.FranchiseTracking(
                    title_id=title["id"],
                    status=record.status,
                    progress=record.progress,
                    volume_progress=record.volume_progress,
                )
            )
    return d.Franchise(
        franchise_id=row["id"],
        name=row["name"],
        revision=row["revision"],
        titles=[await s.title_view(db, title) for title in ids],
        relations=[
            d.Relation(
                relation_id=item["id"],
                from_title_id=item["from_title_id"],
                to_title_id=item["to_title_id"],
                relation_type=item["relation_type"],
                verified=False,
                provenance="Manual relationship",
            )
            for item in found
        ],
        tracking=tracking,
    )


async def create(db: AsyncSession, user: UUID, body: d.FranchiseCreate) -> d.Franchise:
    await s.title_row(db, body.title_id)
    name = await o.name_available(db, franchises, body.name)
    row = await s.one(
        db,
        insert(franchises)
        .values(user_id=user, name=body.name, normalized_name=name)
        .returning(franchises),
    )
    assert row is not None
    await db.execute(
        insert(franchise_titles).values(
            user_id=user, franchise_id=row["id"], title_id=body.title_id
        )
    )
    return await view(db, row)


async def rename(db: AsyncSession, id: UUID, body: d.NamedPatch) -> d.Franchise:
    row = await o.owned(db, franchises, id)
    s.revision(row, body.expected_revision, "franchise")
    key = await o.name_available(db, franchises, body.name, id)
    if row["name"] != body.name:
        row = await o.touch(db, franchises, row, name=body.name, normalized_name=key)
    return await view(db, row)


async def link(db: AsyncSession, user: UUID, id: UUID, body: d.RelationCreate) -> d.Franchise:
    row = await o.owned(db, franchises, id)
    s.revision(row, body.expected_revision, "franchise")
    if body.from_title_id is None or body.from_title_id == body.to_title_id:
        raise s.invalid("Choose two different visible titles.")
    await s.title_row(db, body.from_title_id)
    await s.title_row(db, body.to_title_id)
    existing = await s.one(
        db,
        select(media_relations).where(
            media_relations.c.owner_user_id == user,
            media_relations.c.from_title_id == body.from_title_id,
            media_relations.c.to_title_id == body.to_title_id,
            media_relations.c.relation_type == body.relation_type,
        ),
    )
    if existing:
        if existing["franchise_id"] != id:
            raise s.conflict(
                "RELATION_EXISTS", "The private relationship already belongs to another group."
            )
        return await view(db, row)
    for title_id in (body.from_title_id, body.to_title_id):
        await db.execute(
            pg_insert(franchise_titles)
            .values(user_id=user, franchise_id=id, title_id=title_id)
            .on_conflict_do_nothing()
        )
    await db.execute(
        insert(media_relations).values(
            owner_user_id=user,
            franchise_id=id,
            from_title_id=body.from_title_id,
            to_title_id=body.to_title_id,
            relation_type=body.relation_type,
            provenance="manual",
        )
    )
    return await view(db, await o.touch(db, franchises, row))


async def correct(
    db: AsyncSession, id: UUID, relation_id: UUID, body: d.RelationPatch
) -> d.Franchise:
    row = await o.owned(db, franchises, id)
    s.revision(row, body.expected_revision, "franchise")
    relation = await s.one(
        db,
        select(media_relations).where(
            media_relations.c.id == relation_id, media_relations.c.franchise_id == id
        ),
    )
    if relation is None:
        raise s.unavailable()
    if relation["relation_type"] == body.relation_type:
        return await view(db, row)
    duplicate = await db.scalar(
        select(media_relations.c.id).where(
            media_relations.c.owner_user_id == row["user_id"],
            media_relations.c.from_title_id == relation["from_title_id"],
            media_relations.c.to_title_id == relation["to_title_id"],
            media_relations.c.relation_type == body.relation_type,
        )
    )
    if duplicate:
        raise s.conflict("RELATION_EXISTS", "This relationship already exists.")
    await db.execute(
        update(media_relations)
        .where(media_relations.c.id == relation_id)
        .values(relation_type=body.relation_type, revision=relation["revision"] + 1)
    )
    return await view(db, await o.touch(db, franchises, row))


async def unlink(
    db: AsyncSession, id: UUID, relation_id: UUID, body: RevisionCommand
) -> d.Franchise:
    row = await o.owned(db, franchises, id)
    s.revision(row, body.expected_revision, "franchise")
    deleted = await db.scalar(
        delete(media_relations)
        .where(media_relations.c.id == relation_id, media_relations.c.franchise_id == id)
        .returning(media_relations.c.id)
    )
    if not deleted:
        raise s.unavailable()
    return await view(db, await o.touch(db, franchises, row))


async def remove_title(
    db: AsyncSession, id: UUID, title_id: UUID, body: RevisionCommand
) -> d.Franchise:
    row = await o.owned(db, franchises, id)
    s.revision(row, body.expected_revision, "franchise")
    member = await s.one(
        db,
        select(franchise_titles).where(
            franchise_titles.c.franchise_id == id, franchise_titles.c.title_id == title_id
        ),
    )
    if member is None:
        raise s.unavailable()
    await db.execute(
        delete(media_relations).where(
            media_relations.c.franchise_id == id,
            or_(
                media_relations.c.from_title_id == title_id,
                media_relations.c.to_title_id == title_id,
            ),
        )
    )
    await db.execute(
        delete(franchise_titles).where(
            franchise_titles.c.franchise_id == id, franchise_titles.c.title_id == title_id
        )
    )
    return await view(db, await o.touch(db, franchises, row))
