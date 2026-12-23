// Generated from backend-validated fixture examples. Do not edit.
import type { components as Draft } from "./draft.generated";
import type { components as Live } from "./foundation.generated";

export type FixtureData = {
  "activity": Draft["schemas"]["Page_ActivityEvent_"];
  "analytics": Draft["schemas"]["Analytics"];
  "animeCatalogue": Draft["schemas"]["Page_TitleSummary_"];
  "catalogue": Draft["schemas"]["Page_TitleSummary_"];
  "collections": Draft["schemas"]["Page_Collection_"];
  "dashboard": Draft["schemas"]["Dashboard"];
  "emptyLibrary": Draft["schemas"]["Page_LibraryEntry_"];
  "library": Draft["schemas"]["Page_LibraryEntry_"];
  "mediaDetail": Draft["schemas"]["TitleDetail"];
  "readingCatalogue": Draft["schemas"]["Page_TitleSummary_"];
  "sessionProgress": Draft["schemas"]["SessionProgress"];
};
export const fixtureData: FixtureData = {
  "activity": {
    "has_more": false,
    "items": [
      {
        "action": "complete",
        "correction_eligible": false,
        "effective": false,
        "entry_id": "00000000-0000-0000-0000-000000000014",
        "event_id": "00000000-0000-0000-0000-000000000028",
        "local_date": null,
        "occurred_at": "2026-01-01T12:00:00Z",
        "occurred_on": null,
        "operation_id": null,
        "personal_note": null,
        "recorded_at": "2026-01-01T12:00:00Z",
        "session_id": "00000000-0000-0000-0000-00000000001e",
        "session_number": null,
        "session_revision": null,
        "time_precision": "instant",
        "title": {
          "aliases": [],
          "chapter_total": null,
          "community_rating": null,
          "cover_url": null,
          "display_title": "Violet Observatory",
          "end_date": null,
          "episode_total": null,
          "format": null,
          "genres": [],
          "medium": "reading",
          "metadata_state": "fixture",
          "reading_type": "manhwa",
          "release_status": "ongoing",
          "revision": 1,
          "source_attribution": null,
          "start_date": null,
          "synopsis": null,
          "title_id": "00000000-0000-0000-0000-000000000003",
          "volume_total": null
        },
        "undo_eligible": false,
        "unit_id": null,
        "unit_kind": null,
        "unit_label": "12.5"
      }
    ],
    "next_cursor": null
  },
  "analytics": {
    "completed_chapters": 7,
    "completed_episodes": 0,
    "completed_volumes": 0,
    "date_coverage": null,
    "estimated_seconds": 0,
    "from_date": "2026-01-01",
    "recorded_seconds": 0,
    "to_date": "2026-01-31",
    "unknown_duration_units": 7
  },
  "animeCatalogue": {
    "has_more": false,
    "items": [
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Lantern Orbit",
        "end_date": null,
        "episode_total": 12,
        "format": null,
        "genres": [],
        "medium": "anime",
        "metadata_state": "fixture",
        "reading_type": null,
        "release_status": "completed",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000001",
        "volume_total": null
      }
    ],
    "next_cursor": null
  },
  "catalogue": {
    "has_more": false,
    "items": [
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Lantern Orbit",
        "end_date": null,
        "episode_total": 12,
        "format": null,
        "genres": [],
        "medium": "anime",
        "metadata_state": "fixture",
        "reading_type": null,
        "release_status": "completed",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000001",
        "volume_total": null
      },
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Paper Moon Archive",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manga",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000002",
        "volume_total": null
      },
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Violet Observatory",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manhwa",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000003",
        "volume_total": null
      },
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Cloud Crane Ledger",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manhua",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000004",
        "volume_total": null
      }
    ],
    "next_cursor": null
  },
  "collections": {
    "has_more": false,
    "items": [
      {
        "collection_id": "00000000-0000-0000-0000-000000000032",
        "entry_count": 1,
        "entry_ids": [
          "00000000-0000-0000-0000-000000000014"
        ],
        "name": "Favorites",
        "revision": 1
      }
    ],
    "next_cursor": null
  },
  "dashboard": {
    "active": 1,
    "completed": 0,
    "completed_sessions": 0,
    "continue_items": [
      {
        "entry_id": "00000000-0000-0000-0000-000000000014",
        "favorite": false,
        "finished_on": null,
        "private_notes": null,
        "progress": {
          "completed_canonical": 7,
          "completed_extras": 1,
          "completion_suggested": false,
          "expected_total": null,
          "last_completed_label": "12.5",
          "metadata_mismatch": false,
          "percentage": null,
          "resume_unit": null,
          "skipped": 0,
          "unit_kind": "chapter"
        },
        "rating": null,
        "revision": 1,
        "started_on": null,
        "status": "active",
        "title": {
          "aliases": [],
          "chapter_total": null,
          "community_rating": null,
          "cover_url": null,
          "display_title": "Violet Observatory",
          "end_date": null,
          "episode_total": null,
          "format": null,
          "genres": [],
          "medium": "reading",
          "metadata_state": "fixture",
          "reading_type": "manhwa",
          "release_status": "ongoing",
          "revision": 1,
          "source_attribution": null,
          "start_date": null,
          "synopsis": null,
          "title_id": "00000000-0000-0000-0000-000000000003",
          "volume_total": null
        },
        "updated_at": null,
        "volume_progress": null
      }
    ],
    "dropped": 0,
    "historical_completed_titles": 0,
    "on_hold": 0,
    "planned": 0,
    "reading": 0,
    "recent_activity": [
      {
        "action": "complete",
        "correction_eligible": false,
        "effective": false,
        "entry_id": "00000000-0000-0000-0000-000000000014",
        "event_id": "00000000-0000-0000-0000-000000000028",
        "local_date": null,
        "occurred_at": "2026-01-01T12:00:00Z",
        "occurred_on": null,
        "operation_id": null,
        "personal_note": null,
        "recorded_at": "2026-01-01T12:00:00Z",
        "session_id": "00000000-0000-0000-0000-00000000001e",
        "session_number": null,
        "session_revision": null,
        "time_precision": "instant",
        "title": {
          "aliases": [],
          "chapter_total": null,
          "community_rating": null,
          "cover_url": null,
          "display_title": "Violet Observatory",
          "end_date": null,
          "episode_total": null,
          "format": null,
          "genres": [],
          "medium": "reading",
          "metadata_state": "fixture",
          "reading_type": "manhwa",
          "release_status": "ongoing",
          "revision": 1,
          "source_attribution": null,
          "start_date": null,
          "synopsis": null,
          "title_id": "00000000-0000-0000-0000-000000000003",
          "volume_total": null
        },
        "undo_eligible": false,
        "unit_id": null,
        "unit_kind": null,
        "unit_label": "12.5"
      }
    ],
    "watching": 0
  },
  "emptyLibrary": {
    "has_more": false,
    "items": [],
    "next_cursor": null
  },
  "library": {
    "has_more": false,
    "items": [
      {
        "entry_id": "00000000-0000-0000-0000-000000000014",
        "favorite": false,
        "finished_on": null,
        "private_notes": null,
        "progress": {
          "completed_canonical": 7,
          "completed_extras": 1,
          "completion_suggested": false,
          "expected_total": null,
          "last_completed_label": "12.5",
          "metadata_mismatch": false,
          "percentage": null,
          "resume_unit": null,
          "skipped": 0,
          "unit_kind": "chapter"
        },
        "rating": null,
        "revision": 1,
        "started_on": null,
        "status": "active",
        "title": {
          "aliases": [],
          "chapter_total": null,
          "community_rating": null,
          "cover_url": null,
          "display_title": "Violet Observatory",
          "end_date": null,
          "episode_total": null,
          "format": null,
          "genres": [],
          "medium": "reading",
          "metadata_state": "fixture",
          "reading_type": "manhwa",
          "release_status": "ongoing",
          "revision": 1,
          "source_attribution": null,
          "start_date": null,
          "synopsis": null,
          "title_id": "00000000-0000-0000-0000-000000000003",
          "volume_total": null
        },
        "updated_at": null,
        "volume_progress": null
      }
    ],
    "next_cursor": null
  },
  "mediaDetail": {
    "aliases": [
      "Observatory of Violet"
    ],
    "chapter_total": null,
    "community_rating": null,
    "cover_url": null,
    "display_title": "Violet Observatory",
    "end_date": null,
    "episode_total": null,
    "format": null,
    "genres": [],
    "medium": "reading",
    "metadata_state": "fixture",
    "original_title": null,
    "origins": [],
    "reading_type": "manhwa",
    "release_status": "ongoing",
    "revision": 1,
    "source_attribution": null,
    "start_date": null,
    "synopsis": null,
    "title_id": "00000000-0000-0000-0000-000000000003",
    "volume_total": null
  },
  "readingCatalogue": {
    "has_more": false,
    "items": [
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Paper Moon Archive",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manga",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000002",
        "volume_total": null
      },
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Violet Observatory",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manhwa",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000003",
        "volume_total": null
      },
      {
        "aliases": [],
        "chapter_total": null,
        "community_rating": null,
        "cover_url": null,
        "display_title": "Cloud Crane Ledger",
        "end_date": null,
        "episode_total": null,
        "format": null,
        "genres": [],
        "medium": "reading",
        "metadata_state": "fixture",
        "reading_type": "manhua",
        "release_status": "ongoing",
        "revision": 1,
        "source_attribution": null,
        "start_date": null,
        "synopsis": null,
        "title_id": "00000000-0000-0000-0000-000000000004",
        "volume_total": null
      }
    ],
    "next_cursor": null
  },
  "sessionProgress": {
    "has_more": false,
    "items": [
      {
        "completed_at": null,
        "completed_on": null,
        "completion_event_id": null,
        "completion_precision": null,
        "display_label": "12.5",
        "edition": null,
        "is_extra": false,
        "order_key": 12500,
        "personal_note": null,
        "private": false,
        "revision": 1,
        "runtime_seconds": null,
        "state": "completed",
        "unit_class": "standard",
        "unit_id": "00000000-0000-0000-0000-00000000000a",
        "unit_key": "12.5",
        "unit_kind": "chapter"
      },
      {
        "completed_at": null,
        "completed_on": null,
        "completion_event_id": null,
        "completion_precision": null,
        "display_label": "13",
        "edition": null,
        "is_extra": false,
        "order_key": 13000,
        "personal_note": null,
        "private": false,
        "revision": 1,
        "runtime_seconds": null,
        "state": "unlogged",
        "unit_class": "standard",
        "unit_id": "00000000-0000-0000-0000-00000000000b",
        "unit_key": "13",
        "unit_kind": "chapter"
      }
    ],
    "next_cursor": null,
    "session": {
      "completed_at": null,
      "completed_on": null,
      "entry_id": "00000000-0000-0000-0000-000000000014",
      "progress": {
        "completed_canonical": 7,
        "completed_extras": 1,
        "completion_suggested": false,
        "expected_total": null,
        "last_completed_label": "12.5",
        "metadata_mismatch": false,
        "percentage": null,
        "resume_unit": null,
        "skipped": 0,
        "unit_kind": "chapter"
      },
      "revision": 1,
      "session_id": "00000000-0000-0000-0000-00000000001e",
      "session_number": 1,
      "started_at": null,
      "started_on": null,
      "status": "active",
      "volume_progress": null
    }
  }
};
export const fixtureCapabilities: Live["schemas"]["Capabilities"] = {
  "ai": false,
  "analytics": false,
  "authentication": false,
  "automatic_discovery": false,
  "candidate_import": false,
  "catalogue": false,
  "collections": false,
  "kitsu": false,
  "library": false,
  "manual_tracking": false,
  "myanimelist": false,
  "offline_sync": false,
  "progress": false,
  "recommendations": false,
  "reminders": false,
  "tier_lists": false
};
