"""Frozen initial schema: 0003_tracking."""

from alembic import op

revision = "0003_tracking"
down_revision = "0002_catalogue"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE TABLE ani.library_entries (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tstatus VARCHAR(12) DEFAULT 'planned' NOT NULL, \n\trating NUMERIC, \n\tfavorite BOOLEAN DEFAULT false NOT NULL, \n\tprivate_notes TEXT, \n\tprivate_review TEXT, \n\tpriority INTEGER, \n\tresume_link TEXT, \n\tstarted_on DATE, \n\tfinished_on DATE, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_library_entries PRIMARY KEY (id), \n\tCONSTRAINT ck_library_entries_status CHECK (status IN ('planned','active','completed','on_hold','dropped')), \n\tCONSTRAINT ck_library_entries_rating CHECK (rating BETWEEN 0 AND 10 AND rating*2=trunc(rating*2)), \n\tCONSTRAINT ck_library_entries_revision CHECK (revision > 0), \n\tCONSTRAINT uq_library_title UNIQUE (user_id, title_id), \n\tCONSTRAINT uq_library_owner_id UNIQUE (user_id, id), \n\tCONSTRAINT uq_library_owner_id_title UNIQUE (user_id, id, title_id), \n\tCONSTRAINT fk_library_entries_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id), \n\tCONSTRAINT fk_library_entries_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id)\n)"
    )
    op.execute(
        "CREATE INDEX ix_library_status ON ani.library_entries (user_id, status, updated_at)"
    )
    op.execute(
        "CREATE TABLE ani.tracking_sessions (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\tentry_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tsession_number INTEGER NOT NULL, \n\tstatus VARCHAR(12) NOT NULL, \n\tstarted_at TIMESTAMP WITH TIME ZONE, \n\tstarted_on DATE, \n\tcompleted_at TIMESTAMP WITH TIME ZONE, \n\tcompleted_on DATE, \n\tcompletion_recorded_at TIMESTAMP WITH TIME ZONE, \n\tresume_unit_id UUID, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_tracking_sessions PRIMARY KEY (id), \n\tCONSTRAINT fk_session_owned_entry FOREIGN KEY(user_id, entry_id, title_id) REFERENCES ani.library_entries (user_id, id, title_id), \n\tCONSTRAINT fk_session_resume FOREIGN KEY(title_id, resume_unit_id) REFERENCES ani.media_units (title_id, id), \n\tCONSTRAINT uq_session_number UNIQUE (entry_id, session_number), \n\tCONSTRAINT uq_session_owner_title UNIQUE (user_id, id, title_id), \n\tCONSTRAINT ck_tracking_sessions_valid_numbers CHECK (session_number >= 1 AND revision > 0), \n\tCONSTRAINT ck_tracking_sessions_status CHECK (status IN ('active','paused','completed','abandoned')), \n\tCONSTRAINT fk_tracking_sessions_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_session_open ON ani.tracking_sessions (entry_id) WHERE status IN ('active', 'paused')"
    )
    op.execute(
        "CREATE TABLE ani.sync_operations (\n\tuser_id UUID NOT NULL, \n\toperation_id UUID NOT NULL, \n\toperation_kind VARCHAR(50) NOT NULL, \n\trequest_fingerprint VARCHAR(64) NOT NULL, \n\tresult_status VARCHAR(20), \n\tresource_id UUID, \n\toutcome_code VARCHAR(50), \n\tresponse_version BIGINT, \n\tsafe_response JSONB, \n\trecorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_sync_operations PRIMARY KEY (user_id, operation_id), \n\tCONSTRAINT fk_sync_operations_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.progress_events (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tsession_id UUID NOT NULL, \n\tunit_id UUID NOT NULL, \n\toperation_id UUID NOT NULL, \n\tevent_ordinal INTEGER DEFAULT 0 NOT NULL, \n\taction VARCHAR(10) NOT NULL, \n\tfrom_state VARCHAR(10), \n\tto_state VARCHAR(10) NOT NULL, \n\toccurred_at TIMESTAMP WITH TIME ZONE, \n\toccurred_on DATE, \n\ttime_precision VARCHAR(10) NOT NULL, \n\trecorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tduration_seconds INTEGER, \n\tduration_kind VARCHAR(10), \n\treverses_event_id UUID, \n\tcorrection_reason TEXT, \n\tCONSTRAINT pk_progress_events PRIMARY KEY (id), \n\tCONSTRAINT fk_event_owned_session FOREIGN KEY(user_id, session_id, title_id) REFERENCES ani.tracking_sessions (user_id, id, title_id), \n\tCONSTRAINT fk_event_unit FOREIGN KEY(title_id, unit_id) REFERENCES ani.media_units (title_id, id), \n\tCONSTRAINT fk_event_operation FOREIGN KEY(user_id, operation_id) REFERENCES ani.sync_operations (user_id, operation_id), \n\tCONSTRAINT uq_event_operation_ordinal UNIQUE (user_id, operation_id, event_ordinal), \n\tCONSTRAINT uq_event_owned_unit UNIQUE (user_id, session_id, unit_id, id), \n\tCONSTRAINT fk_event_reversal FOREIGN KEY(user_id, session_id, unit_id, reverses_event_id) REFERENCES ani.progress_events (user_id, session_id, unit_id, id), \n\tCONSTRAINT ck_progress_events_ordinal CHECK (event_ordinal >= 0), \n\tCONSTRAINT ck_progress_events_action CHECK (action IN ('complete','skip','clear','correct','undo')), \n\tCONSTRAINT ck_progress_events_states CHECK (to_state IN ('completed','skipped','unlogged') AND (from_state IS NULL OR from_state IN ('completed','skipped','unlogged'))), \n\tCONSTRAINT ck_progress_events_precision CHECK ((time_precision='instant' AND occurred_at IS NOT NULL AND occurred_on IS NULL) OR\n    (time_precision='date' AND occurred_on IS NOT NULL AND occurred_at IS NULL) OR\n    (time_precision='unknown' AND occurred_at IS NULL AND occurred_on IS NULL)), \n\tCONSTRAINT ck_progress_events_duration CHECK ((duration_seconds IS NULL AND duration_kind IS NULL) OR\n    (duration_seconds >= 0 AND duration_seconds IS NOT NULL AND duration_kind IS NOT NULL\n    AND duration_kind IN ('recorded','estimated'))), \n\tCONSTRAINT fk_progress_events_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute("CREATE INDEX ix_progress_day ON ani.progress_events (user_id, occurred_on)")
    op.execute("CREATE INDEX ix_progress_occurred ON ani.progress_events (user_id, occurred_at)")
    op.execute("CREATE INDEX ix_progress_recorded ON ani.progress_events (user_id, recorded_at)")
    op.execute(
        "CREATE TABLE ani.unit_progress (\n\tuser_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tsession_id UUID NOT NULL, \n\tunit_id UUID NOT NULL, \n\tstate VARCHAR(10) NOT NULL, \n\tlatest_event_id UUID NOT NULL, \n\tcompletion_event_id UUID, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_unit_progress PRIMARY KEY (session_id, unit_id), \n\tCONSTRAINT fk_projection_owned_session FOREIGN KEY(user_id, session_id, title_id) REFERENCES ani.tracking_sessions (user_id, id, title_id), \n\tCONSTRAINT fk_projection_unit FOREIGN KEY(title_id, unit_id) REFERENCES ani.media_units (title_id, id), \n\tCONSTRAINT fk_projection_latest FOREIGN KEY(user_id, session_id, unit_id, latest_event_id) REFERENCES ani.progress_events (user_id, session_id, unit_id, id), \n\tCONSTRAINT fk_projection_completion FOREIGN KEY(user_id, session_id, unit_id, completion_event_id) REFERENCES ani.progress_events (user_id, session_id, unit_id, id), \n\tCONSTRAINT ck_unit_progress_state CHECK ((state='completed' AND completion_event_id IS NOT NULL) OR\n           (state IN ('skipped','unlogged') AND completion_event_id IS NULL)), \n\tCONSTRAINT fk_unit_progress_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute("CREATE INDEX ix_projection_state ON ani.unit_progress (session_id, state)")


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
