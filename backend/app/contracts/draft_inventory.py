"""Section 10 draft endpoint inventory and validated synthetic examples."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from . import draft as d
from .common import OperationReceipt, Page, PageQuery, RetryableCommand, RevisionCommand
from .foundation import Profile

Model = type[BaseModel]


@dataclass(frozen=True)
class DraftEndpoint:
    method: str
    path: str
    phase: str
    response: Model
    request: Model | None = None
    query: Model | None = None
    success_status: int = 200


def ep(
    method: str,
    path: str,
    phase: str,
    response: Model,
    request: Model | None = None,
    query: Model | None = None,
    success_status: int = 200,
):
    return DraftEndpoint(method, "/v1" + path, phase, response, request, query, success_status)


ENDPOINTS = (
    ep("PATCH", "/me", "5", Profile, d.PreferencesPatch),
    ep("GET", "/catalog/search", "5", Page[d.TitleSummary], query=d.CatalogueQuery),
    ep("GET", "/catalog/candidates", "5.2.1", d.CandidatePage, query=d.CandidateQuery),
    ep(
        "GET",
        "/catalog/candidates/{provider}/{source_type}/{source_id}",
        "5.2.1",
        d.CatalogueCandidate,
    ),
    ep("GET", "/catalog/titles/{title_id}", "5", d.TitleDetail),
    ep("POST", "/catalog/manual", "5", d.ManualResult, d.ManualCreate, success_status=201),
    ep("PATCH", "/catalog/manual/{title_id}", "5", d.ManualResult, d.ManualPatch),
    ep("GET", "/catalog/titles/{title_id}/units", "5/6A", Page[d.Unit], query=PageQuery),
    ep("POST", "/catalog/titles/{title_id}/units", "6A", d.Unit, d.UnitCreate, success_status=201),
    ep("PATCH", "/catalog/titles/{title_id}/units/{unit_id}", "6A", d.Unit, d.UnitPatch),
    ep("GET", "/library", "5", Page[d.LibraryEntry], query=d.LibraryQuery),
    ep("POST", "/library", "5", d.LibraryResult, d.LibraryAdd, success_status=201),
    ep("GET", "/library/{entry_id}", "5", d.LibraryEntry),
    ep("PATCH", "/library/{entry_id}", "5", d.LibraryResult, d.LibraryPatch),
    ep("DELETE", "/library/{entry_id}", "5", OperationReceipt, query=RevisionCommand),
    ep("GET", "/library/{entry_id}/sessions", "5/6A", Page[d.Session], query=PageQuery),
    ep("POST", "/library/{entry_id}/sessions", "5", d.Session, d.SessionStart, success_status=201),
    ep("GET", "/sessions/{session_id}/progress", "5/6A", d.SessionProgress, query=PageQuery),
    ep("POST", "/sessions/{session_id}/progress", "5/6A", d.ProgressResult, d.ProgressCommand),
    ep(
        "POST",
        "/sessions/{session_id}/progress/preview",
        "6A",
        d.RangePreviewResult,
        d.RangePreview,
    ),
    ep("POST", "/sessions/{session_id}/complete", "5", d.Session, RevisionCommand),
    ep("POST", "/sessions/{session_id}/resume", "6A", d.Session, d.ResumeCommand),
    ep("GET", "/dashboard", "5", d.Dashboard),
    ep("GET", "/activity", "5/6A", Page[d.ActivityEvent], query=d.ActivityQuery),
    ep("GET", "/collections", "6B", Page[d.CollectionSummary], query=PageQuery),
    ep("POST", "/collections", "6B", d.Collection, d.CollectionCreate, success_status=201),
    ep("GET", "/collections/{collection_id}", "6B", d.Collection),
    ep("PATCH", "/collections/{collection_id}", "6B", d.Collection, d.CollectionPatch),
    ep("DELETE", "/collections/{collection_id}", "6B", OperationReceipt, query=RevisionCommand),
    ep(
        "POST",
        "/collections/{collection_id}/items/{entry_id}",
        "6B",
        d.Collection,
        d.MembershipCommand,
    ),
    ep(
        "DELETE",
        "/collections/{collection_id}/items/{entry_id}",
        "6B",
        d.Collection,
        query=d.MembershipCommand,
    ),
    ep("GET", "/tags", "6B", Page[d.Tag], query=PageQuery),
    ep("POST", "/tags", "6B", d.Tag, d.NamedCreate, success_status=201),
    ep("PATCH", "/tags/{tag_id}", "6B", d.Tag, d.NamedPatch),
    ep("DELETE", "/tags/{tag_id}", "6B", OperationReceipt, query=RevisionCommand),
    ep("POST", "/library/{entry_id}/tags/{tag_id}", "6B", d.LibraryResult, d.TagMembershipCommand),
    ep(
        "DELETE",
        "/library/{entry_id}/tags/{tag_id}",
        "6B",
        d.LibraryResult,
        query=d.TagMembershipCommand,
    ),
    ep("POST", "/library/bulk", "6B", d.BulkLibraryResult, d.BulkLibraryCommand),
    ep("GET", "/franchises", "6B", Page[d.FranchiseSummary], query=PageQuery),
    ep("POST", "/franchises", "6B", d.Franchise, d.FranchiseCreate, success_status=201),
    ep("GET", "/franchises/{franchise_id}", "6B", d.Franchise),
    ep("PATCH", "/franchises/{franchise_id}", "6B", d.Franchise, d.NamedPatch),
    ep(
        "POST",
        "/franchises/{franchise_id}/relations",
        "6B",
        d.Franchise,
        d.RelationCreate,
        success_status=201,
    ),
    ep(
        "PATCH",
        "/franchises/{franchise_id}/relations/{relation_id}",
        "6B",
        d.Franchise,
        d.RelationPatch,
    ),
    ep(
        "DELETE",
        "/franchises/{franchise_id}/relations/{relation_id}",
        "6B",
        d.Franchise,
        query=RevisionCommand,
    ),
    ep(
        "DELETE",
        "/franchises/{franchise_id}/titles/{title_id}",
        "6B",
        d.Franchise,
        query=RevisionCommand,
    ),
    ep("GET", "/releases", "6B", Page[d.Release], query=d.ReleaseQuery),
    ep("POST", "/releases", "6B", d.Release, d.ReleaseCreate, success_status=201),
    ep("PATCH", "/releases/{release_id}", "6B", d.Release, d.ReleasePatch),
    ep("GET", "/catalog/titles/{title_id}/refresh", "6B", d.MetadataRefreshResult),
    ep(
        "POST", "/catalog/titles/{title_id}/refresh", "6B", d.MetadataRefreshResult, RevisionCommand
    ),
    ep("GET", "/reminders", "6E", Page[d.Reminder], query=PageQuery),
    ep("POST", "/reminders", "6E", d.Reminder, d.ReminderCreate, success_status=201),
    ep("PATCH", "/reminders/{id}", "6E", d.Reminder, d.ReminderPatch),
    ep("DELETE", "/reminders/{id}", "6E", OperationReceipt, query=RevisionCommand),
    ep("GET", "/notifications", "6E", Page[d.Notification], query=PageQuery),
    ep("PATCH", "/notifications/{id}", "6E", d.Notification, RevisionCommand),
    ep("GET", "/analytics", "6D", d.Analytics, query=d.DateRange),
    ep("GET", "/recommendations", "6D", Page[d.Recommendation], query=PageQuery),
    ep("POST", "/recommendations/feedback", "6D", OperationReceipt, d.RecommendationFeedback),
    ep("PATCH", "/recommendation-preferences", "6D", OperationReceipt, d.RecommendationPreferences),
    ep("POST", "/imports/preview", "6C", d.ImportReport, d.ImportPreview),
    ep("GET", "/imports/{id}", "6C", d.ImportReport),
    ep("POST", "/imports/{id}/commit", "6C", d.ImportReport, d.ImportCommit),
    ep("POST", "/imports/{id}/rollback", "6C", d.ImportReport, RevisionCommand),
    ep("GET", "/export", "6C", d.ExportResult, query=d.ExportQuery),
    ep("POST", "/sync", "6C", d.SyncResult, d.SyncBatch),
    ep("GET", "/sync/changes", "6C", Page[d.SyncChange], query=PageQuery),
    ep("POST", "/me/deletion", "6C", d.DeletionStatus, d.DeletionCommand, success_status=202),
    ep("GET", "/me/deletion-status", "6C", d.DeletionStatus),
    ep("POST", "/ai/consent", "6E", OperationReceipt, d.AiConsent),
    ep("DELETE", "/ai/consent", "6E", OperationReceipt, query=RetryableCommand),
    ep("GET", "/insights", "6D/6E", Page[d.Insight], query=PageQuery),
    ep("GET", "/tier-lists", "6E", Page[d.TierList], query=PageQuery),
    ep("POST", "/tier-lists", "6E", d.TierList, d.TierListCreate, success_status=201),
)


def uid(value: int) -> str:
    return str(UUID(int=value))


def examples() -> tuple[dict[Model, BaseModel], dict[str, BaseModel]]:
    out: dict[Model, BaseModel] = {}

    def add(model: Model, **data: Any) -> Any:
        value = model.model_validate(data)
        out[model] = value
        return value

    def page(model: Model, *items: BaseModel) -> Any:
        return add(Page[model], items=list(items), next_cursor=None, has_more=False)  # type: ignore[valid-type]

    instant = "2026-01-01T12:00:00Z"
    operation = {"operation_id": uid(100)}
    revision = {**operation, "expected_revision": 1}
    add(PageQuery)
    add(d.CatalogueQuery, query="Violet", medium="reading")
    add(d.CandidateQuery, query="Synthetic Garden", media_type="anime")
    add(d.LibraryQuery, status="active", sort="updated_at")
    add(d.DateRange, from_date="2026-01-01", to_date="2026-01-31")
    add(d.ActivityQuery, medium="reading", action="complete")
    add(RetryableCommand, **operation)
    add(RevisionCommand, **revision)
    receipt = add(OperationReceipt, **operation, outcome="applied", revision=2)

    anime = add(
        d.TitleSummary,
        title_id=uid(1),
        display_title="Lantern Orbit",
        medium="anime",
        episode_total=12,
        release_status="completed",
        metadata_state="fixture",
        revision=1,
    )
    reading = [
        d.TitleSummary.model_validate(
            {
                "title_id": uid(i),
                "display_title": name,
                "medium": "reading",
                "reading_type": kind,
                "release_status": "ongoing",
                "metadata_state": "fixture",
                "revision": 1,
            }
        )
        for i, name, kind in (
            (2, "Paper Moon Archive", "manga"),
            (3, "Violet Observatory", "manhwa"),
            (4, "Cloud Crane Ledger", "manhua"),
        )
    ]
    catalog_page = page(d.TitleSummary, anime, *reading)
    anime_page = Page[d.TitleSummary](items=[anime], next_cursor=None, has_more=False)
    reading_page = Page[d.TitleSummary](items=reading, next_cursor=None, has_more=False)
    detail = add(
        d.TitleDetail, **(reading[1].model_dump() | {"aliases": ["Observatory of Violet"]})
    )
    source = add(
        d.SourceReference,
        provider="fixture",
        source_type="manhwa",
        source_id="violet-observatory",
        attribution="AniChronicles synthetic fixture",
    )
    add(
        d.ManualCreate,
        **operation,
        display_title="Violet Observatory",
        medium="reading",
        reading_type="manhwa",
        add_to_library=True,
    )
    add(d.ManualPatch, **revision, chapter_total=None, synopsis="Fictional description")
    candidate = add(
        d.CatalogueCandidate,
        source={
            "provider": "kitsu",
            "source_type": "anime",
            "source_id": "42",
            "attribution": "Synthetic Kitsu candidate",
        },
        display_title="Synthetic Garden",
        medium="anime",
        episode_total=12,
        community_rating={"value": 82.25, "scale": 100},
    )
    add(d.CandidatePage, items=[candidate], next_offset=None)
    unit = add(
        d.Unit,
        unit_id=uid(10),
        unit_kind="chapter",
        unit_key="12.5",
        display_label="12.5",
        order_key=12500,
        state="completed",
    )
    next_unit = d.Unit(
        unit_id=UUID(uid(11)),
        unit_kind="chapter",
        unit_key="13",
        display_label="13",
        order_key=13000,
    )
    add(
        d.UnitCreate,
        **revision,
        unit_kind="chapter",
        unit_key="12.5",
        display_label="12.5",
        order_key=12500,
    )
    add(d.UnitPatch, **revision, display_label="12.5", order_key=12500)
    unit_page = page(d.Unit, unit, next_unit)
    summary = add(
        d.ProgressSummary,
        unit_kind="chapter",
        completed_canonical=7,
        completed_extras=1,
        skipped=0,
        expected_total=None,
        percentage=None,
        last_completed_label="12.5",
    )
    entry = add(
        d.LibraryEntry,
        entry_id=uid(20),
        title=reading[1],
        status="active",
        rating=None,
        progress=summary,
        revision=1,
    )
    library = page(d.LibraryEntry, entry)
    add(d.ManualResult, title=detail, library_entry=entry, receipt=receipt)
    add(d.LibraryAdd, **operation, candidate=source)
    add(d.LibraryPatch, **revision, rating=8.5, private_notes="Resume after the arc.")
    add(d.LibraryResult, entry=entry, receipt=receipt)
    add(d.PreferencesPatch, **revision, theme="dark", spoiler_protection=True)
    add(
        Profile,
        user_id=uid(90),
        display_name="Fictional member",
        avatar_url=None,
        time_zone="UTC",
        theme="system",
        preferences={},
        account_state="active",
        revision=1,
        created_at=instant,
        updated_at=instant,
    )
    session = add(
        d.Session,
        session_id=uid(30),
        entry_id=entry.entry_id,
        session_number=1,
        status="active",
        progress=summary,
        revision=1,
    )
    page(d.Session, session)
    add(d.SessionStart, **revision, mode="first_pass")
    add(d.ResumeCommand, **revision, unit_id=unit.unit_id)
    command = add(
        d.ProgressCommand,
        **revision,
        action="complete_unit",
        unit_id=unit.unit_id,
        time_precision="instant",
        occurred_at=instant,
    )
    add(
        d.RangePreview,
        expected_revision=1,
        from_unit_id=unit.unit_id,
        to_unit_id=next_unit.unit_id,
        action="complete",
    )
    add(
        d.RangePreviewResult,
        session_id=session.session_id,
        revision=1,
        affected_unit_ids=[unit.unit_id, next_unit.unit_id],
        progress_after=summary,
    )
    add(d.ProgressResult, **receipt.model_dump(), session_id=session.session_id, progress=summary)
    session_progress = add(d.SessionProgress, session=session, **unit_page.model_dump())
    activity = add(
        d.ActivityEvent,
        event_id=uid(40),
        entry_id=entry.entry_id,
        session_id=session.session_id,
        title=reading[1],
        action="complete",
        unit_label="12.5",
        occurred_at=instant,
        occurred_on=None,
        time_precision="instant",
        recorded_at=instant,
    )
    activities = page(d.ActivityEvent, activity)
    dashboard = add(
        d.Dashboard,
        planned=0,
        active=1,
        completed=0,
        on_hold=0,
        dropped=0,
        continue_items=[entry],
        recent_activity=[activity],
    )
    add(d.NamedCreate, **operation, name="Favorites")
    add(d.NamedPatch, **revision, name="Favorites")
    collection = add(
        d.Collection,
        collection_id=uid(50),
        name="Favorites",
        entry_ids=[entry.entry_id],
        entry_count=1,
        revision=1,
    )
    collections = page(d.Collection, collection)
    summary_collection = add(
        d.CollectionSummary,
        collection_id=collection.collection_id,
        name=collection.name,
        entry_count=1,
        revision=1,
    )
    page(d.CollectionSummary, summary_collection)
    add(d.CollectionCreate, **operation, name="Weekend list", description="Synthetic collection")
    add(
        d.CollectionPatch,
        **revision,
        name="Weekend list",
        description="Synthetic edited collection",
    )
    add(d.MembershipCommand, **revision, entry_revision=1)
    add(d.TagMembershipCommand, **revision, tag_revision=1)
    add(
        d.BulkLibraryCommand,
        **operation,
        entries=[{"entry_id": entry.entry_id, "expected_revision": 1}],
        action="favorite",
        favorite=True,
    )
    add(d.BulkLibraryResult, **operation, affected=1, unchanged=0)
    tag = add(d.Tag, tag_id=uid(51), name="Adventure", revision=1)
    page(d.Tag, tag)
    add(
        d.RelationCreate,
        **revision,
        from_title_id=reading[1].title_id,
        to_title_id=anime.title_id,
        relation_type="adaptation",
    )
    add(d.RelationPatch, **revision, relation_type="side_story")
    add(d.FranchiseCreate, **operation, name="Synthetic series", title_id=anime.title_id)
    franchise_summary = add(
        d.FranchiseSummary, franchise_id=uid(52), name="Synthetic series", revision=1, title_count=2
    )
    page(d.FranchiseSummary, franchise_summary)
    relation = add(
        d.Relation,
        from_title_id=reading[1].title_id,
        to_title_id=anime.title_id,
        relation_type="adaptation",
        verified=False,
    )
    add(
        d.Franchise,
        franchise_id=uid(52),
        name="Fictional Lantern series",
        titles=[anime, reading[1]],
        relations=[relation],
    )
    release = add(
        d.Release,
        release_id=uid(53),
        title=reading[1],
        unit_label=None,
        release_at=None,
        release_on=None,
        certainty="unknown",
    )
    page(d.Release, release)
    add(d.ReleaseQuery, medium="reading", tracked_only=True)
    add(
        d.ReleaseCreate,
        **operation,
        title_id=anime.title_id,
        certainty="confirmed",
        release_on="2026-01-01",
    )
    add(
        d.ReleasePatch,
        **revision,
        certainty="tentative",
        release_on="2026-01-02",
        release_state="rescheduled",
    )
    add(
        d.MetadataRefreshResult,
        status="manual_title",
        title_id=anime.title_id,
        missing_fields=["synopsis"],
    )
    add(d.ReminderCreate, **operation, title_id=anime.title_id, remind_at=instant)
    add(d.ReminderPatch, **revision, remind_at=instant, enabled=False)
    reminder = add(
        d.Reminder,
        reminder_id=uid(54),
        title_id=anime.title_id,
        remind_at=instant,
        enabled=True,
        revision=1,
    )
    page(d.Reminder, reminder)
    notification = add(
        d.Notification,
        notification_id=uid(55),
        message="Fictional reminder",
        read=False,
        created_at=instant,
        revision=1,
    )
    page(d.Notification, notification)
    analytics = add(
        d.Analytics,
        from_date="2026-01-01",
        to_date="2026-01-31",
        completed_episodes=0,
        completed_chapters=7,
        completed_volumes=0,
        recorded_seconds=0,
        estimated_seconds=0,
        unknown_duration_units=7,
        date_coverage=None,
    )
    recommendation = add(
        d.Recommendation, candidate=reading[0], reason="Fictional genre match", score=0.5
    )
    page(d.Recommendation, recommendation)
    add(d.RecommendationFeedback, **operation, title_id=anime.title_id, feedback="dismiss")
    add(d.RecommendationPreferences, **revision, enabled=False, preferred_genres=[])
    add(d.ImportPreview, **operation, format="json", upload_id=uid(56))
    add(d.ImportCommit, **revision, decisions=[{"row_id": uid(57), "action": "skip"}])
    add(
        d.ImportReport,
        import_id=uid(58),
        state="preview",
        matched=0,
        ambiguous=1,
        rejected=0,
        revision=1,
    )
    add(d.ExportQuery, format="json")
    add(d.ExportResult, export_id=uid(59), state="pending", expires_at=None)
    add(
        d.SyncBatch,
        operations=[
            {
                "operation_id": uid(100),
                "resource_type": "session",
                "resource_id": session.session_id,
                "expected_revision": 1,
                "action": "progress",
                "payload": command,
            }
        ],
    )
    add(
        d.SyncResult,
        receipts=[{"operation_id": uid(100), "outcome": "applied", "revision": 2}],
        next_cursor=None,
    )
    change = add(
        d.SyncChange,
        resource_type="library_entry",
        resource_id=entry.entry_id,
        revision=2,
        tombstone=False,
        changed_at=instant,
    )
    page(d.SyncChange, change)
    add(d.DeletionCommand, **operation, confirmation="DELETE_MY_ACCOUNT")
    add(d.DeletionStatus, state="deletion_pending", requested_at=instant)
    add(d.AiConsent, **operation, allow=False, scope="insights")
    insight = add(
        d.Insight,
        insight_id=uid(60),
        summary="Fictional progress summary.",
        evidence=["Seven chapters"],
        method="deterministic",
    )
    page(d.Insight, insight)
    add(d.TierListCreate, **operation, name="Fictional tier list", tiers=["A", "B"])
    tier = add(
        d.TierList,
        tier_list_id=uid(61),
        name="Fictional tier list",
        tiers=[{"name": "A", "entry_ids": [entry.entry_id]}],
        revision=1,
    )
    page(d.TierList, tier)
    fixtures = {
        "dashboard": dashboard,
        "catalogue": catalog_page,
        "animeCatalogue": anime_page,
        "readingCatalogue": reading_page,
        "mediaDetail": detail,
        "library": library,
        "emptyLibrary": Page[d.LibraryEntry](items=[], next_cursor=None, has_more=False),
        "sessionProgress": session_progress,
        "activity": activities,
        "collections": collections,
        "analytics": analytics,
    }
    return out, fixtures
