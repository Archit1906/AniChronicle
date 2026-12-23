"""Authenticated Phase 6B library, franchise and manual release routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.contracts import draft as d
from app.contracts.common import OperationReceipt, Page, PageQuery, RevisionCommand
from app.contracts.errors import error_responses
from app.db.models import collections, franchises, tags
from app.modules.auth.verification import User

from . import franchise as f
from . import organization as o
from . import releases as r
from . import service as s

router = APIRouter(prefix="/v1", tags=["Library organization"])
ERRORS = error_responses(400, 401, 403, 404, 408, 409, 413, 422, 503)
RevisionQuery = Annotated[int, Query(ge=1)]


def confirmed(operation_id: UUID, expected_revision: int, confirm: bool) -> RevisionCommand:
    if not confirm:
        raise s.invalid("Confirm the removal.")
    return RevisionCommand(operation_id=operation_id, expected_revision=expected_revision)


@router.get("/collections", response_model=Page[d.CollectionSummary], responses=ERRORS)
async def list_collections(user: User, query: Annotated[PageQuery, Query()]):
    async with s.account(user.subject) as db:
        return await o.list_collections(db, query)


@router.post("/collections", response_model=d.Collection, status_code=201, responses=ERRORS)
async def create_collection(user: User, body: d.CollectionCreate):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "collection.create",
            body,
            d.Collection,
            lambda: o.create_collection(db, user.subject, body),
        )


@router.get("/collections/{collection_id}", response_model=d.Collection, responses=ERRORS)
async def read_collection(user: User, collection_id: UUID):
    async with s.account(user.subject) as db:
        return await o.collection_view(db, await o.owned(db, collections, collection_id))


@router.patch("/collections/{collection_id}", response_model=d.Collection, responses=ERRORS)
async def patch_collection(user: User, collection_id: UUID, body: d.CollectionPatch):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"collection.patch:{collection_id}",
            body,
            d.Collection,
            lambda: o.patch_collection(db, collection_id, body),
        )


@router.delete("/collections/{collection_id}", response_model=OperationReceipt, responses=ERRORS)
async def delete_collection(
    user: User,
    collection_id: UUID,
    operation_id: UUID,
    expected_revision: RevisionQuery,
    confirm: bool,
):
    body = confirmed(operation_id, expected_revision, confirm)
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"collection.delete:{collection_id}",
            body,
            OperationReceipt,
            lambda: o.remove_named(db, collections, collection_id, body),
        )


async def collection_membership(
    user: User, collection_id: UUID, entry_id: UUID, body: d.MembershipCommand, add: bool
):
    async with s.account(user.subject, write=True) as db:

        async def apply():
            await o.bulk(
                db,
                user.subject,
                d.BulkLibraryCommand(
                    operation_id=body.operation_id,
                    entries=[d.BulkEntry(entry_id=entry_id, expected_revision=body.entry_revision)],
                    action="add_collection" if add else "remove_collection",
                    target_id=collection_id,
                    target_revision=body.expected_revision,
                ),
            )
            return await o.collection_view(db, await o.owned(db, collections, collection_id))

        return await s.command(
            db,
            user.subject,
            f"collection.member:{collection_id}:{entry_id}:{add}",
            body,
            d.Collection,
            apply,
        )


@router.post(
    "/collections/{collection_id}/items/{entry_id}", response_model=d.Collection, responses=ERRORS
)
async def add_member(user: User, collection_id: UUID, entry_id: UUID, body: d.MembershipCommand):
    return await collection_membership(user, collection_id, entry_id, body, True)


@router.delete(
    "/collections/{collection_id}/items/{entry_id}", response_model=d.Collection, responses=ERRORS
)
async def remove_member(
    user: User,
    collection_id: UUID,
    entry_id: UUID,
    operation_id: UUID,
    expected_revision: RevisionQuery,
    entry_revision: RevisionQuery,
):
    body = d.MembershipCommand(
        operation_id=operation_id,
        expected_revision=expected_revision,
        entry_revision=entry_revision,
    )
    return await collection_membership(user, collection_id, entry_id, body, False)


@router.get("/tags", response_model=Page[d.Tag], responses=ERRORS)
async def list_tags(user: User, query: Annotated[PageQuery, Query()]):
    async with s.account(user.subject) as db:
        return await o.list_tags(db, query)


@router.post("/tags", response_model=d.Tag, status_code=201, responses=ERRORS)
async def create_tag(user: User, body: d.NamedCreate):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "tag.create",
            body,
            d.Tag,
            lambda: o.create_tag(db, user.subject, body),
        )


@router.patch("/tags/{tag_id}", response_model=d.Tag, responses=ERRORS)
async def patch_tag(user: User, tag_id: UUID, body: d.NamedPatch):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"tag.patch:{tag_id}",
            body,
            d.Tag,
            lambda: o.patch_tag(db, tag_id, body),
        )


@router.delete("/tags/{tag_id}", response_model=OperationReceipt, responses=ERRORS)
async def delete_tag(
    user: User, tag_id: UUID, operation_id: UUID, expected_revision: RevisionQuery, confirm: bool
):
    body = confirmed(operation_id, expected_revision, confirm)
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"tag.delete:{tag_id}",
            body,
            OperationReceipt,
            lambda: o.remove_named(db, tags, tag_id, body),
        )


async def tag_membership(
    user: User, entry_id: UUID, tag_id: UUID, body: d.TagMembershipCommand, add: bool
):
    async with s.account(user.subject, write=True) as db:

        async def apply():
            result = await o.bulk(
                db,
                user.subject,
                d.BulkLibraryCommand(
                    operation_id=body.operation_id,
                    entries=[
                        d.BulkEntry(entry_id=entry_id, expected_revision=body.expected_revision)
                    ],
                    action="apply_tag" if add else "remove_tag",
                    target_id=tag_id,
                    target_revision=body.tag_revision,
                ),
            )
            row = await s.entry_row(db, entry_id)
            return d.LibraryResult(
                entry=await s.entry_view(db, row),
                receipt=s.receipt(body, row["revision"], bool(result.affected)),
            )

        return await s.command(
            db, user.subject, f"tag.member:{entry_id}:{tag_id}:{add}", body, d.LibraryResult, apply
        )


@router.post("/library/{entry_id}/tags/{tag_id}", response_model=d.LibraryResult, responses=ERRORS)
async def add_tag(user: User, entry_id: UUID, tag_id: UUID, body: d.TagMembershipCommand):
    return await tag_membership(user, entry_id, tag_id, body, True)


@router.delete(
    "/library/{entry_id}/tags/{tag_id}", response_model=d.LibraryResult, responses=ERRORS
)
async def detach_tag(
    user: User,
    entry_id: UUID,
    tag_id: UUID,
    operation_id: UUID,
    expected_revision: RevisionQuery,
    tag_revision: RevisionQuery,
):
    body = d.TagMembershipCommand(
        operation_id=operation_id, expected_revision=expected_revision, tag_revision=tag_revision
    )
    return await tag_membership(user, entry_id, tag_id, body, False)


@router.post("/library/bulk", response_model=d.BulkLibraryResult, responses=ERRORS)
async def bulk_library(user: User, body: d.BulkLibraryCommand):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "library.bulk",
            body,
            d.BulkLibraryResult,
            lambda: o.bulk(db, user.subject, body),
        )


@router.get("/franchises", response_model=Page[d.FranchiseSummary], responses=ERRORS)
async def list_franchises(user: User, query: Annotated[PageQuery, Query()]):
    async with s.account(user.subject) as db:
        return await f.list_franchises(db, query)


@router.post("/franchises", response_model=d.Franchise, status_code=201, responses=ERRORS)
async def create_franchise(user: User, body: d.FranchiseCreate):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "franchise.create",
            body,
            d.Franchise,
            lambda: f.create(db, user.subject, body),
        )


@router.get("/franchises/{franchise_id}", response_model=d.Franchise, responses=ERRORS)
async def read_franchise(user: User, franchise_id: UUID):
    async with s.account(user.subject) as db:
        return await f.view(db, await o.owned(db, franchises, franchise_id))


@router.patch("/franchises/{franchise_id}", response_model=d.Franchise, responses=ERRORS)
async def rename_franchise(user: User, franchise_id: UUID, body: d.NamedPatch):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"franchise.rename:{franchise_id}",
            body,
            d.Franchise,
            lambda: f.rename(db, franchise_id, body),
        )


@router.post(
    "/franchises/{franchise_id}/relations",
    response_model=d.Franchise,
    status_code=201,
    responses=ERRORS,
)
async def add_relation(user: User, franchise_id: UUID, body: d.RelationCreate):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"relation.add:{franchise_id}",
            body,
            d.Franchise,
            lambda: f.link(db, user.subject, franchise_id, body),
        )


@router.patch(
    "/franchises/{franchise_id}/relations/{relation_id}",
    response_model=d.Franchise,
    responses=ERRORS,
)
async def patch_relation(user: User, franchise_id: UUID, relation_id: UUID, body: d.RelationPatch):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"relation.patch:{franchise_id}:{relation_id}",
            body,
            d.Franchise,
            lambda: f.correct(db, franchise_id, relation_id, body),
        )


@router.delete(
    "/franchises/{franchise_id}/relations/{relation_id}",
    response_model=d.Franchise,
    responses=ERRORS,
)
async def delete_relation(
    user: User,
    franchise_id: UUID,
    relation_id: UUID,
    operation_id: UUID,
    expected_revision: RevisionQuery,
    confirm: bool,
):
    body = confirmed(operation_id, expected_revision, confirm)
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"relation.delete:{franchise_id}:{relation_id}",
            body,
            d.Franchise,
            lambda: f.unlink(db, franchise_id, relation_id, body),
        )


@router.delete(
    "/franchises/{franchise_id}/titles/{title_id}", response_model=d.Franchise, responses=ERRORS
)
async def delete_franchise_title(
    user: User,
    franchise_id: UUID,
    title_id: UUID,
    operation_id: UUID,
    expected_revision: RevisionQuery,
    confirm: bool,
):
    body = confirmed(operation_id, expected_revision, confirm)
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"franchise.remove:{franchise_id}:{title_id}",
            body,
            d.Franchise,
            lambda: f.remove_title(db, franchise_id, title_id, body),
        )


@router.get("/releases", response_model=Page[d.Release], responses=ERRORS)
async def list_releases(user: User, query: Annotated[d.ReleaseQuery, Query()]):
    async with s.account(user.subject) as db:
        return await r.list_releases(db, query)


@router.post("/releases", response_model=d.Release, status_code=201, responses=ERRORS)
async def create_release(user: User, body: d.ReleaseCreate):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "release.create",
            body,
            d.Release,
            lambda: r.create(db, user.subject, body),
        )


@router.patch("/releases/{release_id}", response_model=d.Release, responses=ERRORS)
async def patch_release(user: User, release_id: UUID, body: d.ReleasePatch):
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"release.patch:{release_id}",
            body,
            d.Release,
            lambda: r.patch(db, release_id, body),
        )


@router.get(
    "/catalog/titles/{title_id}/refresh", response_model=d.MetadataRefreshResult, responses=ERRORS
)
async def refresh_status(user: User, title_id: UUID):
    async with s.account(user.subject) as db:
        return await r.metadata_status(db, title_id)


@router.post(
    "/catalog/titles/{title_id}/refresh", response_model=d.MetadataRefreshResult, responses=ERRORS
)
async def request_refresh(user: User, title_id: UUID, body: RevisionCommand):
    async with s.account(user.subject, write=True) as db:

        async def apply():
            row = await s.title_row(db, title_id)
            s.revision(row, body.expected_revision, "media_title")
            # No approved live provider storage or refresh capability exists.
            return await r.metadata_status(db, title_id)

        return await s.command(
            db, user.subject, f"metadata.refresh:{title_id}", body, d.MetadataRefreshResult, apply
        )
