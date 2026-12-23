"""Core data model. Migrations are frozen SQL snapshots, never live imports."""

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import registry

metadata = MetaData(
    schema="ani",
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    },
)
mapper_registry = registry(metadata=metadata)


def uuid(name, *args, **kwargs):
    return Column(name, Uuid(as_uuid=True), *args, **kwargs)


def pk():
    return uuid("id", primary_key=True, server_default=text("gen_random_uuid()"))


def owner(name="user_id", nullable=False):
    return uuid(name, ForeignKey("ani.profiles.user_id"), nullable=nullable)


def stamps():
    return [
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ]


def rev():
    return Column("revision", BigInteger, nullable=False, server_default=text("1"))


def check(sql, name):
    return CheckConstraint(sql, name=name)


def unique(*names, name):
    return UniqueConstraint(*names, name=name)


def fk(cols, refs, name, **kwargs):
    return ForeignKeyConstraint(cols, refs, name=name, **kwargs)


def table(name, *args):
    return Table(name, metadata, *args)


def kind_check():
    return check("unit_kind IN ('episode','chapter','volume')", "unit_kind")


profiles = table(
    "profiles",
    uuid("user_id", primary_key=True),
    Column("display_name", String(100), nullable=False),
    Column("avatar_url", Text),
    Column("time_zone", String(80), nullable=False, server_default="UTC"),
    Column("theme", String(10), nullable=False, server_default="system"),
    Column("preferences", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("account_state", String(20), nullable=False, server_default="active"),
    rev(),
    *stamps(),
    check("theme IN ('system','light','dark')", "theme"),
    check("account_state IN ('active','deletion_pending')", "state"),
    check("revision > 0", "revision"),
)

media_titles = table(
    "media_titles",
    pk(),
    owner("owner_user_id", True),
    Column("display_title", String(300), nullable=False),
    Column("original_title", Text),
    Column("aliases", ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    Column("manual_genres", ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    Column("medium", String(10), nullable=False),
    Column("reading_type", String(20)),
    Column("origin_country", String(2)),
    Column("format", String(50)),
    Column("edition_key", Text),
    Column("release_status", String(30)),
    Column("synopsis", Text),
    Column("cover_url", Text),
    Column("source_url", Text),
    Column("source_updated_at", DateTime(timezone=True)),
    Column("release_year", Integer),
    Column("start_date", Date),
    Column("end_date", Date),
    Column("episode_total", Integer),
    Column("chapter_total", Integer),
    Column("volume_total", Integer),
    Column("content_rating", String(12)),
    Column("source_rating", Numeric(8, 3)),
    Column("source_rating_scale", Numeric(8, 3)),
    Column("metadata_state", String(20), nullable=False, server_default="manual"),
    rev(),
    *stamps(),
    check(
        """(medium='anime' AND reading_type IS NULL AND chapter_total IS NULL
          AND volume_total IS NULL) OR (medium='reading' AND reading_type IS NOT NULL
          AND reading_type IN ('manga','manhwa','manhua','unclassified')
          AND episode_total IS NULL)""",
        "medium",
    ),
    check("episode_total >= 0 AND chapter_total >= 0 AND volume_total >= 0", "totals"),
    check("content_rating IN ('general','mature')", "content_rating"),
    check(
        """(metadata_state='manual' AND owner_user_id IS NOT NULL) OR
          (metadata_state IN ('provider','fixture') AND owner_user_id IS NULL)""",
        "scope",
    ),
    check("revision > 0", "revision"),
)
Index("ix_titles_owner_name", media_titles.c.owner_user_id, media_titles.c.display_title)

external_identifiers = table(
    "external_identifiers",
    pk(),
    uuid("title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    Column("provider", String(50), nullable=False),
    Column("source_type", String(50), nullable=False),
    Column("source_id", String(200), nullable=False),
    Column("first_seen_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("last_verified_at", DateTime(timezone=True)),
    Column("attribution", Text),
    Column("provenance_ref", Text),
    unique("provider", "source_type", "source_id", name="uq_external_identity"),
)

media_units = table(
    "media_units",
    pk(),
    uuid("title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    owner("owner_user_id", True),
    Column("unit_kind", String(10), nullable=False),
    Column("unit_key", String(200), nullable=False),
    Column("display_label", String(100), nullable=False),
    Column("order_key", BigInteger, nullable=False),
    Column("is_extra", Boolean, nullable=False, server_default=text("false")),
    Column("runtime_seconds", Integer),
    Column("edition", String(80)),
    Column("unit_class", String(12), nullable=False, server_default=text("'standard'")),
    Column("provider_unit_ref", Text),
    Column("source", Text),
    rev(),
    *stamps(),
    kind_check(),
    check("runtime_seconds > 0", "runtime"),
    check("unit_class IN ('standard','prologue','special','bonus','ova')", "unit_class"),
    check("revision > 0", "revision"),
    unique("title_id", "id", name="uq_unit_title_id"),
)
Index(
    "uq_unit_shared_key",
    media_units.c.title_id,
    media_units.c.unit_kind,
    media_units.c.unit_key,
    unique=True,
    postgresql_where=media_units.c.owner_user_id.is_(None),
)
Index(
    "uq_unit_private_key",
    media_units.c.owner_user_id,
    media_units.c.title_id,
    media_units.c.unit_kind,
    media_units.c.unit_key,
    unique=True,
    postgresql_where=media_units.c.owner_user_id.is_not(None),
)
Index("ix_unit_order", media_units.c.title_id, media_units.c.unit_kind, media_units.c.order_key)

genres = table(
    "genres",
    pk(),
    Column("slug", String(100), nullable=False, unique=True),
    Column("display_name", String(100), nullable=False),
)
media_genres = table(
    "media_genres",
    uuid("title_id", ForeignKey("ani.media_titles.id"), primary_key=True),
    uuid("genre_id", ForeignKey("ani.genres.id"), primary_key=True),
    Column("provenance", Text),
)
media_relations = table(
    "media_relations",
    pk(),
    uuid("from_title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    uuid("to_title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    owner("owner_user_id", True),
    Column("relation_type", String(40), nullable=False),
    Column("provenance", Text),
    uuid("franchise_id"),
    rev(),
    fk(
        ["owner_user_id", "franchise_id"],
        ["ani.franchises.user_id", "ani.franchises.id"],
        "fk_relation_franchise",
        ondelete="CASCADE",
    ),
    fk(
        ["franchise_id", "from_title_id"],
        ["ani.franchise_titles.franchise_id", "ani.franchise_titles.title_id"],
        "fk_relation_from_member",
    ),
    fk(
        ["franchise_id", "to_title_id"],
        ["ani.franchise_titles.franchise_id", "ani.franchise_titles.title_id"],
        "fk_relation_to_member",
    ),
    check("franchise_id IS NULL OR owner_user_id IS NOT NULL", "private_franchise"),
    check("from_title_id <> to_title_id", "no_self"),
)
Index(
    "uq_relation_shared",
    media_relations.c.from_title_id,
    media_relations.c.to_title_id,
    media_relations.c.relation_type,
    unique=True,
    postgresql_where=media_relations.c.owner_user_id.is_(None),
)
Index(
    "uq_relation_private",
    media_relations.c.owner_user_id,
    media_relations.c.from_title_id,
    media_relations.c.to_title_id,
    media_relations.c.relation_type,
    unique=True,
    postgresql_where=media_relations.c.owner_user_id.is_not(None),
)

library_entries = table(
    "library_entries",
    pk(),
    owner(),
    uuid("title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    Column("status", String(12), nullable=False, server_default="planned"),
    Column("rating", Numeric()),
    Column("favorite", Boolean, nullable=False, server_default=text("false")),
    Column("private_notes", Text),
    Column("private_review", Text),
    Column("priority", Integer),
    Column("resume_link", Text),
    Column("started_on", Date),
    Column("finished_on", Date),
    Column("archived_at", DateTime(timezone=True)),
    rev(),
    *stamps(),
    check("status IN ('planned','active','completed','on_hold','dropped')", "status"),
    check("rating BETWEEN 0 AND 10 AND rating*2=trunc(rating*2)", "rating"),
    check("revision > 0", "revision"),
    unique("user_id", "title_id", name="uq_library_title"),
    unique("user_id", "id", name="uq_library_owner_id"),
    unique("user_id", "id", "title_id", name="uq_library_owner_id_title"),
)
Index(
    "ix_library_status",
    library_entries.c.user_id,
    library_entries.c.status,
    library_entries.c.updated_at,
)

tracking_sessions = table(
    "tracking_sessions",
    pk(),
    owner(),
    uuid("entry_id", nullable=False),
    uuid("title_id", nullable=False),
    Column("session_number", Integer, nullable=False),
    Column("status", String(12), nullable=False),
    Column("started_at", DateTime(timezone=True)),
    Column("started_on", Date),
    Column("completed_at", DateTime(timezone=True)),
    Column("completed_on", Date),
    Column("completion_recorded_at", DateTime(timezone=True)),
    uuid("resume_unit_id"),
    rev(),
    *stamps(),
    fk(
        ["user_id", "entry_id", "title_id"],
        ["ani.library_entries.user_id", "ani.library_entries.id", "ani.library_entries.title_id"],
        "fk_session_owned_entry",
    ),
    fk(
        ["title_id", "resume_unit_id"],
        ["ani.media_units.title_id", "ani.media_units.id"],
        "fk_session_resume",
    ),
    unique("entry_id", "session_number", name="uq_session_number"),
    unique("user_id", "id", "title_id", name="uq_session_owner_title"),
    check("session_number >= 1 AND revision > 0", "valid_numbers"),
    check("status IN ('active','paused','completed','abandoned')", "status"),
)
Index(
    "uq_session_open",
    tracking_sessions.c.entry_id,
    unique=True,
    postgresql_where=tracking_sessions.c.status.in_(["active", "paused"]),
)

sync_operations = table(
    "sync_operations",
    uuid("user_id", ForeignKey("ani.profiles.user_id"), primary_key=True),
    uuid("operation_id", primary_key=True),
    Column("operation_kind", String(50), nullable=False),
    Column("request_fingerprint", String(64), nullable=False),
    Column("result_status", String(20)),
    uuid("resource_id"),
    Column("outcome_code", String(50)),
    Column("response_version", BigInteger),
    Column("safe_response", JSONB),
    Column("recorded_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
)

progress_events = table(
    "progress_events",
    pk(),
    owner(),
    uuid("title_id", nullable=False),
    uuid("session_id", nullable=False),
    uuid("unit_id", nullable=False),
    uuid("operation_id", nullable=False),
    Column("event_ordinal", Integer, nullable=False, server_default=text("0")),
    Column("action", String(10), nullable=False),
    Column("from_state", String(10)),
    Column("to_state", String(10), nullable=False),
    Column("occurred_at", DateTime(timezone=True)),
    Column("occurred_on", Date),
    Column("time_precision", String(10), nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("duration_seconds", Integer),
    Column("duration_kind", String(10)),
    uuid("reverses_event_id"),
    Column("correction_reason", Text),
    Column("personal_note", Text),
    uuid("previous_completion_event_id"),
    fk(
        ["user_id", "session_id", "unit_id", "previous_completion_event_id"],
        [
            "ani.progress_events.user_id",
            "ani.progress_events.session_id",
            "ani.progress_events.unit_id",
            "ani.progress_events.id",
        ],
        "fk_event_previous_completion",
    ),
    fk(
        ["user_id", "session_id", "title_id"],
        [
            "ani.tracking_sessions.user_id",
            "ani.tracking_sessions.id",
            "ani.tracking_sessions.title_id",
        ],
        "fk_event_owned_session",
    ),
    fk(
        ["title_id", "unit_id"], ["ani.media_units.title_id", "ani.media_units.id"], "fk_event_unit"
    ),
    fk(
        ["user_id", "operation_id"],
        ["ani.sync_operations.user_id", "ani.sync_operations.operation_id"],
        "fk_event_operation",
    ),
    unique("user_id", "operation_id", "event_ordinal", name="uq_event_operation_ordinal"),
    unique("user_id", "session_id", "unit_id", "id", name="uq_event_owned_unit"),
    fk(
        ["user_id", "session_id", "unit_id", "reverses_event_id"],
        [
            "ani.progress_events.user_id",
            "ani.progress_events.session_id",
            "ani.progress_events.unit_id",
            "ani.progress_events.id",
        ],
        "fk_event_reversal",
    ),
    check("event_ordinal >= 0", "ordinal"),
    check("action IN ('complete','skip','clear','correct','undo')", "action"),
    check(
        "to_state IN ('completed','skipped','unlogged') AND "
        "(from_state IS NULL OR from_state IN ('completed','skipped','unlogged'))",
        "states",
    ),
    check(
        """(time_precision='instant' AND occurred_at IS NOT NULL AND occurred_on IS NULL) OR
    (time_precision='date' AND occurred_on IS NOT NULL AND occurred_at IS NULL) OR
    (time_precision='unknown' AND occurred_at IS NULL AND occurred_on IS NULL)""",
        "precision",
    ),
    check(
        """(duration_seconds IS NULL AND duration_kind IS NULL) OR
    (duration_seconds >= 0 AND duration_seconds IS NOT NULL AND duration_kind IS NOT NULL
    AND duration_kind IN ('recorded','estimated'))""",
        "duration",
    ),
)
Index("ix_progress_recorded", progress_events.c.user_id, progress_events.c.recorded_at)
Index("ix_progress_occurred", progress_events.c.user_id, progress_events.c.occurred_at)
Index("ix_progress_day", progress_events.c.user_id, progress_events.c.occurred_on)

unit_progress = table(
    "unit_progress",
    owner(),
    uuid("title_id", nullable=False),
    uuid("session_id", primary_key=True),
    uuid("unit_id", primary_key=True),
    Column("state", String(10), nullable=False),
    uuid("latest_event_id", nullable=False),
    uuid("completion_event_id"),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    fk(
        ["user_id", "session_id", "title_id"],
        [
            "ani.tracking_sessions.user_id",
            "ani.tracking_sessions.id",
            "ani.tracking_sessions.title_id",
        ],
        "fk_projection_owned_session",
    ),
    fk(
        ["title_id", "unit_id"],
        ["ani.media_units.title_id", "ani.media_units.id"],
        "fk_projection_unit",
    ),
    fk(
        ["user_id", "session_id", "unit_id", "latest_event_id"],
        [
            "ani.progress_events.user_id",
            "ani.progress_events.session_id",
            "ani.progress_events.unit_id",
            "ani.progress_events.id",
        ],
        "fk_projection_latest",
    ),
    fk(
        ["user_id", "session_id", "unit_id", "completion_event_id"],
        [
            "ani.progress_events.user_id",
            "ani.progress_events.session_id",
            "ani.progress_events.unit_id",
            "ani.progress_events.id",
        ],
        "fk_projection_completion",
    ),
    check(
        """(state='completed' AND completion_event_id IS NOT NULL) OR
           (state IN ('skipped','unlogged') AND completion_event_id IS NULL)""",
        "state",
    ),
)
Index("ix_projection_state", unit_progress.c.session_id, unit_progress.c.state)


collections = table(
    "collections",
    pk(),
    owner(),
    Column("name", String(100), nullable=False),
    Column("normalized_name", String(400), nullable=False),
    Column("description", Text),
    rev(),
    *stamps(),
    unique("user_id", "id", name="uq_collection_owner"),
    unique("user_id", "normalized_name", name="uq_collection_name"),
    check("revision > 0", "revision"),
)
collection_items = table(
    "collection_items",
    owner(),
    uuid("collection_id", primary_key=True),
    uuid("entry_id", primary_key=True),
    fk(
        ["user_id", "collection_id"],
        ["ani.collections.user_id", "ani.collections.id"],
        "fk_collection_item_owner",
        ondelete="CASCADE",
    ),
    fk(
        ["user_id", "entry_id"],
        ["ani.library_entries.user_id", "ani.library_entries.id"],
        "fk_collection_item_entry",
    ),
)
tags = table(
    "tags",
    pk(),
    owner(),
    Column("name", String(100), nullable=False),
    Column("normalized_name", String(400), nullable=False),
    rev(),
    *stamps(),
    unique("user_id", "id", name="uq_tag_owner"),
    unique("user_id", "normalized_name", name="uq_tag_name"),
    check("revision > 0", "revision"),
)
entry_tags = table(
    "entry_tags",
    owner(),
    uuid("entry_id", primary_key=True),
    uuid("tag_id", primary_key=True),
    fk(
        ["user_id", "entry_id"],
        ["ani.library_entries.user_id", "ani.library_entries.id"],
        "fk_entry_tag_entry",
    ),
    fk(
        ["user_id", "tag_id"],
        ["ani.tags.user_id", "ani.tags.id"],
        "fk_entry_tag_owner",
        ondelete="CASCADE",
    ),
)
franchises = table(
    "franchises",
    pk(),
    owner(),
    Column("name", String(100), nullable=False),
    Column("normalized_name", String(400), nullable=False),
    rev(),
    *stamps(),
    unique("user_id", "id", name="uq_franchise_owner"),
    unique("user_id", "normalized_name", name="uq_franchise_name"),
    check("revision > 0", "revision"),
)
franchise_titles = table(
    "franchise_titles",
    owner(),
    uuid("franchise_id", primary_key=True),
    uuid("title_id", ForeignKey("ani.media_titles.id"), primary_key=True),
    fk(
        ["user_id", "franchise_id"],
        ["ani.franchises.user_id", "ani.franchises.id"],
        "fk_franchise_title_owner",
        ondelete="CASCADE",
    ),
)
release_events = table(
    "release_events",
    pk(),
    owner(),
    uuid("title_id", ForeignKey("ani.media_titles.id"), nullable=False),
    Column("unit_label", String(100)),
    Column("scheduled_at", DateTime(timezone=True)),
    Column("scheduled_on", Date),
    Column("certainty", String(12), nullable=False),
    Column("release_state", String(12), nullable=False),
    Column("previous_at", DateTime(timezone=True)),
    Column("previous_on", Date),
    rev(),
    *stamps(),
    check("certainty IN ('confirmed','tentative','unknown')", "certainty"),
    check("release_state IN ('scheduled','cancelled','rescheduled')", "state"),
    check(
        "(certainty='unknown' AND scheduled_at IS NULL AND scheduled_on IS NULL) OR "
        "(certainty IN ('confirmed','tentative') AND "
        "((scheduled_at IS NOT NULL) <> (scheduled_on IS NOT NULL)))",
        "schedule_precision",
    ),
    check("previous_at IS NULL OR previous_on IS NULL", "previous_precision"),
    check("revision > 0", "revision"),
)
Index(
    "ix_release_owner_date",
    release_events.c.user_id,
    release_events.c.scheduled_on,
    release_events.c.scheduled_at,
)


# Imperative ORM mapping keeps a single typed SQLAlchemy metadata source for
# migrations, repositories and later domain services.
class Profile:
    pass


class MediaTitle:
    pass


class ExternalIdentifier:
    pass


class MediaUnit:
    pass


class Genre:
    pass


class MediaGenre:
    pass


class MediaRelation:
    pass


class LibraryEntry:
    pass


class TrackingSession:
    pass


class SyncOperation:
    pass


class ProgressEvent:
    pass


class UnitProgress:
    pass


class Collection:
    pass


class CollectionItem:
    pass


class Tag:
    pass


class EntryTag:
    pass


class Franchise:
    pass


class FranchiseTitle:
    pass


class ReleaseEvent:
    pass


for cls, relation in [
    (Profile, profiles),
    (MediaTitle, media_titles),
    (ExternalIdentifier, external_identifiers),
    (MediaUnit, media_units),
    (Genre, genres),
    (MediaGenre, media_genres),
    (MediaRelation, media_relations),
    (LibraryEntry, library_entries),
    (TrackingSession, tracking_sessions),
    (SyncOperation, sync_operations),
    (ProgressEvent, progress_events),
    (UnitProgress, unit_progress),
    (Collection, collections),
    (CollectionItem, collection_items),
    (Tag, tags),
    (EntryTag, entry_tags),
    (Franchise, franchises),
    (FranchiseTitle, franchise_titles),
    (ReleaseEvent, release_events),
]:
    mapper_registry.map_imperatively(cls, relation)
