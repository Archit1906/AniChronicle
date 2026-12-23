from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select

from app.contracts import draft as d
from app.contracts.common import OperationReceipt, Page, PageQuery, RevisionCommand
from app.contracts.errors import error_responses
from app.contracts.foundation import Profile
from app.db.models import media_units, tracking_sessions
from app.modules.auth.verification import User
from app.modules.catalogue.providers.base import MetadataProvider
from app.modules.catalogue.providers.models import MediaKind, SearchRequest, SourceIdentity

from . import private_units as u
from . import service as s
from . import tracking as t
from .candidate import candidate_view, get_candidate_provider

router = APIRouter(prefix="/v1", tags=["Core tracking"])
ERRORS = error_responses(400, 401, 403, 404, 408, 409, 413, 422, 503)


@router.patch("/me", response_model=Profile, responses=ERRORS)
async def patch_profile(user: User, body: d.PreferencesPatch) -> Profile:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "profile.patch",
            body,
            Profile,
            lambda: s.patch_profile(db, user.subject, body),
        )


@router.get("/catalog/search", response_model=Page[d.TitleSummary], responses=ERRORS)
async def search(user: User, query: Annotated[d.CatalogueQuery, Query()]) -> Page[d.TitleSummary]:
    async with s.account(user.subject) as db:
        return await s.search(db, query)


CandidateProvider = Annotated[MetadataProvider, Depends(get_candidate_provider)]
CANDIDATE_ERRORS = error_responses(400, 401, 403, 404, 408, 409, 422, 429, 501, 503)


@router.get("/catalog/candidates", response_model=d.CandidatePage, responses=CANDIDATE_ERRORS)
async def candidates(
    user: User, adapter: CandidateProvider, query: Annotated[d.CandidateQuery, Query()]
) -> d.CandidatePage:
    result = await adapter.search(
        SearchRequest(
            query=query.query,
            media_type=MediaKind(query.media_type) if query.media_type else None,
            limit=query.limit,
            offset=query.offset,
        )
    )
    return d.CandidatePage(
        items=[candidate_view(item) for item in result.items],
        next_offset=result.next_offset,
        partial_coverage=result.partial_coverage,
    )


@router.get(
    "/catalog/candidates/{provider}/{source_type}/{source_id}",
    response_model=d.CatalogueCandidate,
    responses=CANDIDATE_ERRORS,
)
async def candidate_detail(
    user: User,
    adapter: CandidateProvider,
    provider: Literal["kitsu", "wikidata"],
    source_type: MediaKind,
    source_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,80}$")],
) -> d.CatalogueCandidate:
    return candidate_view(
        await adapter.get_title(
            SourceIdentity(provider=provider, source_type=source_type, source_id=source_id)
        )
    )


@router.get("/catalog/titles/{title_id}", response_model=d.TitleDetail, responses=ERRORS)
async def detail(user: User, title_id: UUID) -> d.TitleDetail:
    async with s.account(user.subject) as db:
        return await s.title_view(db, await s.title_row(db, title_id))


@router.post("/catalog/manual", response_model=d.ManualResult, status_code=201, responses=ERRORS)
async def manual(user: User, body: d.ManualCreate) -> d.ManualResult:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            "catalog.manual",
            body,
            d.ManualResult,
            lambda: s.create_manual(db, user.subject, body),
        )


@router.patch("/catalog/manual/{title_id}", response_model=d.ManualResult, responses=ERRORS)
async def edit_manual(user: User, title_id: UUID, body: d.ManualPatch) -> d.ManualResult:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"catalog.patch:{title_id}",
            body,
            d.ManualResult,
            lambda: s.patch_manual(db, user.subject, title_id, body),
        )


@router.get("/catalog/titles/{title_id}/units", response_model=Page[d.Unit], responses=ERRORS)
async def title_units(
    user: User, title_id: UUID, query: Annotated[PageQuery, Query()]
) -> Page[d.Unit]:
    async with s.account(user.subject) as db:
        await s.title_row(db, title_id)
        found, cursor = await s.page_rows(
            db,
            s.unit_statement(title_id, None).order_by(
                media_units.c.unit_kind, media_units.c.order_key, media_units.c.id
            ),
            query,
        )
        return Page[d.Unit](
            items=[s.unit_view(row) for row in found],
            next_cursor=cursor,
            has_more=cursor is not None,
        )


@router.post(
    "/catalog/titles/{title_id}/units", response_model=d.Unit, status_code=201, responses=ERRORS
)
async def create_unit(user: User, title_id: UUID, body: d.UnitCreate) -> d.Unit:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"unit.create:{title_id}",
            body,
            d.Unit,
            lambda: u.create(db, user.subject, title_id, body),
        )


@router.patch("/catalog/titles/{title_id}/units/{unit_id}", response_model=d.Unit, responses=ERRORS)
async def patch_unit(user: User, title_id: UUID, unit_id: UUID, body: d.UnitPatch) -> d.Unit:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"unit.patch:{unit_id}",
            body,
            d.Unit,
            lambda: u.patch(db, user.subject, title_id, unit_id, body),
        )


@router.get("/library", response_model=Page[d.LibraryEntry], responses=ERRORS)
async def read_library(
    user: User, query: Annotated[d.LibraryQuery, Query()]
) -> Page[d.LibraryEntry]:
    async with s.account(user.subject) as db:
        return await s.library(db, query)


@router.post("/library", response_model=d.LibraryResult, status_code=201, responses=ERRORS)
async def add_library(user: User, body: d.LibraryAdd) -> d.LibraryResult:
    async with s.account(user.subject, write=True) as db:

        async def apply() -> d.LibraryResult:
            if body.title_id is None:
                raise s.BoundaryError(
                    503,
                    "PROVIDER_DISABLED",
                    "Automatic discovery is unavailable. Add a manual title.",
                )
            title = await s.title_row(db, body.title_id)
            row, changed = await s.add_entry(db, user.subject, title, body.status)
            return d.LibraryResult(
                entry=await s.entry_view(db, row), receipt=s.receipt(body, row["revision"], changed)
            )

        return await s.command(db, user.subject, "library.add", body, d.LibraryResult, apply)


@router.get("/library/{entry_id}", response_model=d.LibraryEntry, responses=ERRORS)
async def read_entry(user: User, entry_id: UUID) -> d.LibraryEntry:
    async with s.account(user.subject) as db:
        return await s.entry_view(db, await s.entry_row(db, entry_id))


@router.patch("/library/{entry_id}", response_model=d.LibraryResult, responses=ERRORS)
async def patch_entry(user: User, entry_id: UUID, body: d.LibraryPatch) -> d.LibraryResult:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"library.patch:{entry_id}",
            body,
            d.LibraryResult,
            lambda: s.patch_entry(db, user.subject, entry_id, body),
        )


@router.delete("/library/{entry_id}", response_model=OperationReceipt, responses=ERRORS)
async def remove_entry(
    user: User,
    entry_id: UUID,
    operation_id: UUID,
    expected_revision: Annotated[int, Query(ge=1)],
    confirm: bool,
) -> OperationReceipt:
    body = RevisionCommand(operation_id=operation_id, expected_revision=expected_revision)
    if not confirm:
        raise s.invalid("Confirm the library removal.")
    async with s.account(user.subject, write=True) as db:

        async def apply() -> OperationReceipt:
            row = await s.entry_row(db, entry_id, allow_archived=True)
            s.revision(row, body.expected_revision, "library_entry")
            if row["archived_at"] is not None:
                return s.receipt(body, row["revision"], False)
            await s.transition(db, user.subject, row, "dropped")
            updated = await s.touch_entry(db, row, archived_at=s.now())
            return s.receipt(body, updated["revision"])

        return await s.command(
            db, user.subject, f"library.remove:{entry_id}", body, OperationReceipt, apply
        )


@router.get("/library/{entry_id}/sessions", response_model=Page[d.Session], responses=ERRORS)
async def read_sessions(
    user: User, entry_id: UUID, query: Annotated[PageQuery, Query()]
) -> Page[d.Session]:
    async with s.account(user.subject) as db:
        await s.entry_row(db, entry_id)
        found, cursor = await s.page_rows(
            db,
            select(tracking_sessions)
            .where(tracking_sessions.c.entry_id == entry_id)
            .order_by(tracking_sessions.c.session_number),
            query,
        )
        return Page[d.Session](
            items=[await s.session_view(db, row) for row in found],
            next_cursor=cursor,
            has_more=cursor is not None,
        )


@router.post(
    "/library/{entry_id}/sessions", response_model=d.Session, status_code=201, responses=ERRORS
)
async def start_session(user: User, entry_id: UUID, body: d.SessionStart) -> d.Session:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"session.start:{entry_id}",
            body,
            d.Session,
            lambda: t.start(db, user.subject, entry_id, body),
        )


@router.get("/sessions/{session_id}/progress", response_model=d.SessionProgress, responses=ERRORS)
async def progress(
    user: User, session_id: UUID, query: Annotated[PageQuery, Query()]
) -> d.SessionProgress:
    async with s.account(user.subject) as db:
        return await t.progress_page(db, session_id, query)


@router.post("/sessions/{session_id}/progress", response_model=d.ProgressResult, responses=ERRORS)
async def log(user: User, session_id: UUID, body: d.ProgressCommand) -> d.ProgressResult:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"session.progress:{session_id}",
            body,
            d.ProgressResult,
            lambda: t.log(db, user.subject, session_id, body),
        )


@router.post(
    "/sessions/{session_id}/progress/preview", response_model=d.RangePreviewResult, responses=ERRORS
)
async def preview_range(user: User, session_id: UUID, body: d.RangePreview) -> d.RangePreviewResult:
    async with s.account(user.subject) as db:
        return await t.range_preview(db, session_id, body)


@router.post("/sessions/{session_id}/complete", response_model=d.Session, responses=ERRORS)
async def complete(user: User, session_id: UUID, body: RevisionCommand) -> d.Session:
    async with s.account(user.subject, write=True) as db:
        return await s.command(
            db,
            user.subject,
            f"session.complete:{session_id}",
            body,
            d.Session,
            lambda: t.complete(db, session_id, body),
        )


@router.get("/dashboard", response_model=d.Dashboard, responses=ERRORS)
async def dashboard(user: User) -> d.Dashboard:
    async with s.account(user.subject) as db:
        return await t.dashboard(db)


@router.get("/activity", response_model=Page[d.ActivityEvent], responses=ERRORS)
async def activity(user: User, query: Annotated[d.ActivityQuery, Query()]) -> Page[d.ActivityEvent]:
    async with s.account(user.subject) as db:
        return await t.history(db, query)
