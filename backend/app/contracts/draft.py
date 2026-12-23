"""Draft business schemas. These models are never registered as API routes."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from .common import (
    Contract,
    Count,
    Cursor,
    OperationReceipt,
    Page,
    PageQuery,
    RetryableCommand,
    Revision,
    RevisionCommand,
    UtcTimestamp,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Note = Annotated[str, Field(max_length=10000)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Rating = Annotated[float, Field(ge=0, le=10, multiple_of=0.5)]
Percent = Annotated[float, Field(ge=0, le=100)]
Status = Literal["planned", "active", "completed", "on_hold", "dropped"]
Medium = Literal["anime", "reading"]
ReadingType = Literal["manga", "manhwa", "manhua", "unclassified"]
UnitKind = Literal["episode", "chapter", "volume"]
UnitClass = Literal["standard", "prologue", "special", "bonus", "ova"]
Edition = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
OrderKey = Annotated[int, Field(strict=True, ge=0, le=9000000000000)]
ReleaseStatus = Literal["ongoing", "completed", "upcoming", "unknown"]
Theme = Literal["system", "light", "dark"]


class MediaData(Contract):
    display_title: Name
    medium: Medium
    reading_type: ReadingType | None = None
    episode_total: Count | None = None
    chapter_total: Count | None = None
    volume_total: Count | None = None
    release_status: ReleaseStatus = "unknown"
    synopsis: Note | None = None
    start_date: date | None = None
    end_date: date | None = None
    content_rating: Literal["general", "mature"] | None = None
    format: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None

    @model_validator(mode="after")
    def validate_media(self):
        if self.medium == "anime":
            if any(
                value is not None
                for value in (self.reading_type, self.chapter_total, self.volume_total)
            ):
                raise ValueError("Anime supports only episode totals")
        elif self.reading_type is None or self.episode_total is not None:
            raise ValueError("Reading media requires reading type and reading totals")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date precedes start date")
        return self


class SourceReference(Contract):
    provider: Literal["wikidata", "fixture", "kitsu"]
    source_type: Literal["anime", "manga", "manhwa", "manhua"]
    source_id: Annotated[str, Field(min_length=1, max_length=200)]
    attribution: Name
    source_url: str | None = None

    @model_validator(mode="after")
    def validate_identity(self):
        if self.provider == "kitsu" and (
            self.source_type not in ("anime", "manga")
            or not self.source_id.isascii()
            or not self.source_id.isdecimal()
            or self.source_id.startswith("0")
            or len(self.source_id) > 16
        ):
            raise ValueError("Kitsu identity requires a numeric anime or manga resource ID")
        return self


class CommunityRating(Contract):
    value: float = Field(ge=0, allow_inf_nan=False)
    scale: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def within_scale(self):
        if self.value > self.scale:
            raise ValueError("Community rating exceeds its scale")
        return self


class CatalogueCandidate(MediaData):
    """Transient provider candidate; it has no internal catalogue UUID."""

    source: SourceReference
    original_title: Name | None = None
    aliases: list[Name] = Field(default_factory=list, max_length=100)
    genres: list[Name] | None = None
    categories: list[Name] | None = None
    community_rating: CommunityRating | None = None
    reported_episode_count: Count | None = None
    reported_chapter_count: Count | None = None
    reported_volume_count: Count | None = None
    episode_duration_minutes: Count | None = None
    cover_url: str | None = None
    banner_url: str | None = None


class CandidateQuery(Contract):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    media_type: Literal["anime", "manga", "manhwa", "manhua", "unclassified"] | None = None
    offset: int = Field(default=0, ge=0, le=40)
    limit: int = Field(default=10, ge=1, le=10)


class CandidatePage(Contract):
    items: list[CatalogueCandidate] = Field(max_length=10)
    next_offset: Annotated[int, Field(ge=0, le=40)] | None = None
    partial_coverage: bool = True


class TitleSummary(MediaData):
    title_id: UUID
    metadata_state: Literal["manual", "provider", "fixture"]
    cover_url: str | None = None
    source_attribution: Name | None = None
    community_rating: CommunityRating | None = None
    genres: list[ShortName] = Field(default_factory=list, max_length=50)
    aliases: list[Name] = Field(default_factory=list, max_length=100)
    revision: Revision
    last_refreshed_at: UtcTimestamp | None = None


class TitleDetail(TitleSummary):
    original_title: Name | None = None
    aliases: list[Name] = Field(default_factory=list, max_length=100)
    origins: list[SourceReference] = Field(default_factory=list, max_length=20)


class CatalogueQuery(PageQuery):
    query: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    medium: Medium | None = None
    reading_type: ReadingType | None = None
    sort: Literal["title", "relevance", "release_date"] = "relevance"


class ManualCreate(MediaData, RetryableCommand):
    add_to_library: bool = False
    initial_status: Status = "planned"
    original_title: Name | None = None
    aliases: list[Name] = Field(default_factory=list, max_length=100)
    genres: list[ShortName] = Field(default_factory=list, max_length=50)


class ManualPatch(RevisionCommand):
    display_title: Name | None = None
    episode_total: Count | None = None
    chapter_total: Count | None = None
    volume_total: Count | None = None
    release_status: ReleaseStatus | None = None
    synopsis: Note | None = None
    content_rating: Literal["general", "mature"] | None = None
    original_title: Name | None = None
    aliases: list[Name] | None = Field(default=None, max_length=100)
    genres: list[ShortName] | None = Field(default=None, max_length=50)
    format: Annotated[str, Field(min_length=1, max_length=50)] | None = None
    start_date: date | None = None
    end_date: date | None = None


class Unit(Contract):
    unit_id: UUID
    unit_kind: UnitKind
    unit_key: Annotated[str, Field(min_length=1, max_length=200)]
    display_label: Label
    order_key: int
    is_extra: bool = False
    runtime_seconds: Annotated[int, Field(gt=0)] | None = None
    state: Literal["unlogged", "completed", "skipped"] = "unlogged"
    unit_class: UnitClass = "standard"
    edition: Edition | None = None
    private: bool = False
    revision: Revision = 1
    completion_event_id: UUID | None = None
    completed_at: UtcTimestamp | None = None
    completed_on: date | None = None
    completion_precision: Literal["instant", "date", "unknown"] | None = None
    personal_note: Note | None = None


class UnitCreate(RevisionCommand):
    unit_kind: UnitKind
    unit_key: Annotated[str, Field(min_length=1, max_length=200)]
    display_label: Label
    order_key: OrderKey
    is_extra: bool = False
    unit_class: UnitClass = "standard"
    edition: Edition | None = None


class UnitPatch(RevisionCommand):
    display_label: Label
    order_key: OrderKey
    unit_class: UnitClass = "standard"


class ProgressSummary(Contract):
    unit_kind: UnitKind
    completed_canonical: Count
    completed_extras: Count
    skipped: Count
    expected_total: Count | None
    percentage: Percent | None
    resume_unit: Unit | None = None
    last_completed_label: Label | None = None
    completion_suggested: bool = False
    metadata_mismatch: bool = False

    @model_validator(mode="after")
    def validate_unknown_total(self):
        if self.expected_total in (None, 0) and self.percentage is not None:
            raise ValueError("Unknown or zero total requires null percentage")
        return self


class LibraryEntry(Contract):
    entry_id: UUID
    title: TitleSummary
    status: Status
    rating: Rating | None
    favorite: bool = False
    tag_ids: list[UUID] = Field(default_factory=list)
    private_notes: Note | None = None
    started_on: date | None = None
    finished_on: date | None = None
    progress: ProgressSummary | None = None
    volume_progress: ProgressSummary | None = None
    updated_at: UtcTimestamp | None = None
    revision: Revision


class ManualResult(Contract):
    title: TitleDetail
    library_entry: LibraryEntry | None
    receipt: OperationReceipt


class LibraryQuery(PageQuery):
    status: Status | None = None
    medium: Medium | None = None
    reading_type: ReadingType | None = None
    query: Annotated[str, Field(max_length=120)] | None = None
    genre: ShortName | None = None
    favorite: bool | None = None
    tag_id: UUID | None = None
    collection_id: UUID | None = None
    sort: Literal["title", "updated_at", "rating"] = "updated_at"


class LibraryAdd(RetryableCommand):
    title_id: UUID | None = None
    candidate: SourceReference | None = None
    status: Status = "planned"

    @model_validator(mode="after")
    def validate_selection(self):
        if (self.title_id is None) == (self.candidate is None):
            raise ValueError("Select exactly one canonical title or candidate")
        return self


class LibraryPatch(RevisionCommand):
    status: Status | None = None
    rating: Rating | None = None
    favorite: bool | None = None
    private_notes: Note | None = None
    started_on: date | None = None
    finished_on: date | None = None


class LibraryResult(Contract):
    entry: LibraryEntry
    receipt: OperationReceipt


class PreferencesPatch(RevisionCommand):
    display_name: ShortName | None = None
    time_zone: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    theme: Theme | None = None
    spoiler_protection: bool | None = None
    mature_filter: Literal["show", "hide_mature", "known_general_only"] | None = None
    title_language: Literal["default", "english", "japanese"] | None = None
    reduced_motion: Literal["system", "reduce"] | None = None
    preferred_media: list[Literal["anime", "manga", "manhwa", "manhua"]] | None = Field(
        default=None, max_length=4
    )
    favorite_genres: list[ShortName] | None = Field(default=None, max_length=30)


class Session(Contract):
    session_id: UUID
    entry_id: UUID
    session_number: Annotated[int, Field(ge=1)]
    status: Literal["active", "paused", "completed", "abandoned"]
    progress: ProgressSummary
    revision: Revision
    started_at: UtcTimestamp | None = None
    completed_at: UtcTimestamp | None = None
    started_on: date | None = None
    completed_on: date | None = None
    volume_progress: ProgressSummary | None = None


class SessionStart(RevisionCommand):
    mode: Literal["first_pass", "repeat"]


class ResumeCommand(RevisionCommand):
    unit_id: UUID | None


class ProgressCommand(RevisionCommand):
    action: Literal[
        "complete_unit",
        "skip_unit",
        "clear_unit",
        "undo_event",
        "complete_units",
        "complete_through",
        "complete_label",
        "skip_units",
        "clear_units",
        "complete_range",
        "clear_range",
        "correct_event",
        "undo_operation",
    ]
    unit_id: UUID | None = None
    unit_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=100)
    event_id: UUID | None = None
    from_unit_id: UUID | None = None
    target_operation_id: UUID | None = None
    personal_note: Note | None = None
    historical_session: bool = False
    unit_kind: UnitKind | None = None
    unit_label: Label | None = None
    is_extra: bool = False
    time_precision: Literal["instant", "date", "unknown"] = "unknown"
    occurred_at: UtcTimestamp | None = None
    occurred_on: date | None = None

    @model_validator(mode="after")
    def validate_command(self):
        if self.action == "complete_label":
            correct_target = (
                self.unit_kind is not None
                and self.unit_label is not None
                and self.unit_id is None
                and self.unit_ids is None
                and self.event_id is None
            )
        elif self.action in ("undo_event", "correct_event"):
            correct_target = (
                self.event_id is not None and self.unit_id is None and self.unit_ids is None
            )
        elif self.action in ("complete_units", "skip_units", "clear_units"):
            correct_target = (
                self.unit_ids is not None and self.unit_id is None and self.event_id is None
            )
            if self.unit_ids and len(set(self.unit_ids)) != len(self.unit_ids):
                raise ValueError("Batch unit IDs must be unique")
        elif self.action == "undo_operation":
            correct_target = (
                self.target_operation_id is not None
                and self.unit_id is None
                and self.unit_ids is None
                and self.event_id is None
            )
        else:
            correct_target = (
                self.unit_id is not None and self.event_id is None and self.unit_ids is None
            )
        if (self.from_unit_id is not None) != (
            self.action in ("complete_range", "clear_range")
        ) or (self.target_operation_id is not None) != (self.action == "undo_operation"):
            raise ValueError("Progress action has an invalid range or operation")
        if not correct_target or (
            self.action != "complete_label"
            and (self.unit_kind is not None or self.unit_label is not None or self.is_extra)
        ):
            raise ValueError("Progress action has an invalid target")
        if (self.occurred_at is not None) != (self.time_precision == "instant") or (
            self.occurred_on is not None
        ) != (self.time_precision == "date"):
            raise ValueError("Time precision does not agree with the supplied time")
        return self


class RangePreview(Contract):
    expected_revision: Revision
    from_unit_id: UUID
    to_unit_id: UUID
    action: Literal["complete", "clear"]


class RangePreviewResult(Contract):
    session_id: UUID
    revision: Revision
    affected_unit_ids: list[UUID] = Field(max_length=100)
    progress_after: ProgressSummary


class ProgressResult(OperationReceipt):
    session_id: UUID
    progress: ProgressSummary
    volume_progress: ProgressSummary | None = None


class SessionProgress(Page[Unit]):
    session: Session


class ActivityEvent(Contract):
    event_id: UUID
    entry_id: UUID
    session_id: UUID
    title: TitleSummary
    action: Literal["complete", "skip", "clear", "correct", "undo"]
    unit_label: Label
    unit_id: UUID | None = None
    unit_kind: UnitKind | None = None
    undo_eligible: bool = False
    correction_eligible: bool = False
    effective: bool = False
    operation_id: UUID | None = None
    session_number: int | None = None
    session_revision: Revision | None = None
    personal_note: Note | None = None
    local_date: date | None = None
    occurred_at: UtcTimestamp | None
    occurred_on: date | None
    time_precision: Literal["instant", "date", "unknown"]
    recorded_at: UtcTimestamp


class Dashboard(Contract):
    planned: Count
    active: Count
    completed: Count
    completed_sessions: Count = 0
    historical_completed_titles: Count = 0
    on_hold: Count
    dropped: Count
    watching: Count = 0
    reading: Count = 0
    continue_items: list[LibraryEntry] = Field(max_length=20)
    recent_activity: list[ActivityEvent] = Field(max_length=20)


class NamedCreate(RetryableCommand):
    name: ShortName


class NamedPatch(RevisionCommand):
    name: ShortName


class CollectionCreate(NamedCreate):
    description: Note | None = None


class CollectionPatch(NamedPatch):
    description: Note | None = None


class CollectionSummary(Contract):
    collection_id: UUID
    name: ShortName
    description: Note | None = None
    entry_count: Count
    revision: Revision


class Collection(CollectionSummary):
    entry_ids: list[UUID]


class Tag(Contract):
    tag_id: UUID
    name: ShortName
    revision: Revision
    entry_count: Count = 0


class MembershipCommand(RevisionCommand):
    entry_revision: Revision


class TagMembershipCommand(RevisionCommand):
    tag_revision: Revision


class BulkEntry(Contract):
    entry_id: UUID
    expected_revision: Revision


class BulkLibraryCommand(RetryableCommand):
    entries: list[BulkEntry] = Field(min_length=1, max_length=100)
    action: Literal[
        "status", "favorite", "add_collection", "remove_collection", "apply_tag", "remove_tag"
    ]
    status: Status | None = None
    favorite: bool | None = None
    target_id: UUID | None = None
    target_revision: Revision | None = None

    @model_validator(mode="after")
    def validate_action(self):
        if len({item.entry_id for item in self.entries}) != len(self.entries):
            raise ValueError("Duplicate library entry reference")
        if (self.status is not None) != (self.action == "status") or (
            self.favorite is not None
        ) != (self.action == "favorite"):
            raise ValueError("Action and fields do not match")
        membership = self.action not in ("status", "favorite")
        if membership != (self.target_id is not None) or membership != (
            self.target_revision is not None
        ):
            raise ValueError("Membership requires target identity and revision")
        return self


class BulkLibraryResult(Contract):
    operation_id: UUID
    affected: Count
    unchanged: Count


RelationType = Literal[
    "previous_season",
    "next_season",
    "prequel",
    "sequel",
    "side_story",
    "spin_off",
    "special",
    "movie",
    "adaptation",
    "alternative_version",
    "related",
]


class RelationCreate(RevisionCommand):
    from_title_id: UUID | None = None
    to_title_id: UUID
    relation_type: RelationType


class RelationPatch(RevisionCommand):
    relation_type: RelationType


class Relation(Contract):
    relation_id: UUID | None = None
    from_title_id: UUID
    to_title_id: UUID
    relation_type: RelationType
    verified: bool
    provenance: str = "Manual relationship"


class FranchiseCreate(NamedCreate):
    title_id: UUID


class FranchiseSummary(Contract):
    franchise_id: UUID
    name: Name
    revision: Revision = 1
    title_count: Count = 0
    title_ids: list[UUID] = Field(default_factory=list)


class FranchiseTracking(Contract):
    title_id: UUID
    status: Status
    progress: ProgressSummary | None = None
    volume_progress: ProgressSummary | None = None


class Franchise(Contract):
    franchise_id: UUID
    name: Name
    revision: Revision = 1
    titles: list[TitleSummary]
    relations: list[Relation]
    tracking: list[FranchiseTracking] = Field(default_factory=list)


class MetadataRefreshResult(Contract):
    status: Literal["provider_disabled", "manual_title"]
    title_id: UUID
    last_refreshed_at: UtcTimestamp | None = None
    provenance: list[SourceReference] = Field(default_factory=list)
    missing_fields: list[str]
    metadata_mismatch: bool = False


class DateRange(PageQuery):
    from_date: date | None = None
    to_date: date | None = None

    @model_validator(mode="after")
    def validate_range(self):
        if self.from_date and self.to_date and self.to_date < self.from_date:
            raise ValueError("Invalid date range")
        return self


class ActivityQuery(DateRange):
    medium: Medium | None = None
    title_id: UUID | None = None
    session_id: UUID | None = None
    action: Literal["complete", "skip", "clear", "correct", "undo"] | None = None
    unknown_date: bool = False


class ReleaseQuery(DateRange):
    medium: Medium | None = None
    tracked_only: bool = False
    include_unknown: bool = True
    title_id: UUID | None = None


class ReleaseSchedule(Contract):
    unit_label: Label | None = None
    release_at: UtcTimestamp | None = None
    release_on: date | None = None
    certainty: Literal["confirmed", "tentative", "unknown"] = "unknown"
    release_state: Literal["scheduled", "cancelled", "rescheduled"] = "scheduled"

    @model_validator(mode="after")
    def validate_schedule(self):
        count = int(self.release_at is not None) + int(self.release_on is not None)
        if count != (0 if self.certainty == "unknown" else 1):
            raise ValueError("Release date precision must match certainty")
        return self


class ReleaseCreate(ReleaseSchedule, RetryableCommand):
    title_id: UUID


class ReleasePatch(ReleaseSchedule, RevisionCommand):
    pass


class Release(ReleaseSchedule):
    release_id: UUID
    title: TitleSummary
    revision: Revision = 1
    local_date: date | None = None
    previous_at: UtcTimestamp | None = None
    previous_on: date | None = None
    provenance: Literal["manual"] = "manual"


class ReminderCreate(RetryableCommand):
    title_id: UUID
    remind_at: UtcTimestamp


class ReminderPatch(RevisionCommand):
    remind_at: UtcTimestamp
    enabled: bool


class Reminder(Contract):
    reminder_id: UUID
    title_id: UUID
    remind_at: UtcTimestamp
    enabled: bool
    revision: Revision


class Notification(Contract):
    notification_id: UUID
    message: Name
    read: bool
    created_at: UtcTimestamp
    revision: Revision


class Analytics(Contract):
    from_date: date
    to_date: date
    completed_episodes: Count
    completed_chapters: Count
    completed_volumes: Count
    recorded_seconds: Count
    estimated_seconds: Count
    unknown_duration_units: Count
    date_coverage: Percent | None


class Recommendation(Contract):
    candidate: TitleSummary
    reason: Name
    score: Annotated[float, Field(ge=0, le=1)]


class RecommendationFeedback(RetryableCommand):
    title_id: UUID
    feedback: Literal["dismiss", "interested", "ignore"]


class RecommendationPreferences(RevisionCommand):
    enabled: bool
    preferred_genres: list[ShortName] = Field(max_length=30)


class ImportPreview(RetryableCommand):
    format: Literal["json", "csv"]
    upload_id: UUID


class ImportDecision(Contract):
    row_id: UUID
    action: Literal["skip", "merge", "manual"]
    title_id: UUID | None = None


class ImportCommit(RevisionCommand):
    decisions: list[ImportDecision] = Field(max_length=1000)


class ImportReport(Contract):
    import_id: UUID
    state: Literal["preview", "committing", "completed", "failed", "rolled_back"]
    matched: Count
    ambiguous: Count
    rejected: Count
    revision: Revision


class ExportQuery(Contract):
    format: Literal["json", "csv"] = "json"


class ExportResult(Contract):
    export_id: UUID
    state: Literal["pending", "ready", "failed"]
    expires_at: UtcTimestamp | None


class SyncOperation(Contract):
    operation_id: UUID
    resource_type: Literal["library_entry", "session", "profile", "collection"]
    resource_id: UUID
    expected_revision: Revision
    action: Literal["progress", "patch", "remove"]
    payload: LibraryPatch | ProgressCommand | PreferencesPatch | RevisionCommand

    @model_validator(mode="after")
    def validate_receipt_identity(self):
        if (
            self.payload.operation_id != self.operation_id
            or self.payload.expected_revision != self.expected_revision
        ):
            raise ValueError("Sync envelope and command identity must match")
        if self.action == "progress" and (
            self.resource_type != "session" or not isinstance(self.payload, ProgressCommand)
        ):
            raise ValueError("Progress sync requires a session progress command")
        return self


class SyncBatch(Contract):
    operations: list[SyncOperation] = Field(min_length=1, max_length=100)


class SyncReceipt(Contract):
    operation_id: UUID
    outcome: Literal["applied", "replayed", "conflict", "rejected"]
    revision: Revision | None
    error_code: str | None = None


class SyncResult(Contract):
    receipts: list[SyncReceipt] = Field(max_length=100)
    next_cursor: Cursor | None


class SyncChange(Contract):
    resource_type: Literal["library_entry", "session", "profile", "collection"]
    resource_id: UUID
    revision: Revision
    tombstone: bool
    changed_at: UtcTimestamp


class DeletionCommand(RetryableCommand):
    confirmation: Literal["DELETE_MY_ACCOUNT"]


class DeletionStatus(Contract):
    state: Literal["active", "deletion_pending", "completed", "failed"]
    requested_at: UtcTimestamp | None


class AiConsent(RetryableCommand):
    allow: bool
    scope: Literal["recommendations", "insights"]


class Insight(Contract):
    insight_id: UUID
    summary: Note
    evidence: list[ShortName] = Field(max_length=20)
    method: Literal["deterministic", "optional_ai"]


class TierListCreate(NamedCreate):
    tiers: list[ShortName] = Field(min_length=1, max_length=20)


class Tier(Contract):
    name: ShortName
    entry_ids: list[UUID] = Field(max_length=100)


class TierList(Contract):
    tier_list_id: UUID
    name: ShortName
    tiers: list[Tier] = Field(max_length=20)
    revision: Revision
