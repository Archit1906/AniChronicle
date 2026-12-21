"""Explicitly local, fictional seed data. Never use on a hosted database."""

import os
from uuid import UUID

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

A = UUID("00000000-0000-4000-8000-000000000001")
B = UUID("00000000-0000-4000-8000-000000000002")
ANIME = UUID("10000000-0000-4000-8000-000000000001")
MANGA = UUID("10000000-0000-4000-8000-000000000002")
MANHWA = UUID("10000000-0000-4000-8000-000000000003")
MANHUA = UUID("10000000-0000-4000-8000-000000000004")
PRIVATE_A = UUID("10000000-0000-4000-8000-000000000005")
PRIVATE_B = UUID("10000000-0000-4000-8000-000000000006")
UNIT = UUID("20000000-0000-4000-8000-000000000001")
UNIT_B = UUID("20000000-0000-4000-8000-000000000002")
VOLUME = UUID("20000000-0000-4000-8000-000000000003")
ENTRY_A = UUID("30000000-0000-4000-8000-000000000001")
ENTRY_B = UUID("30000000-0000-4000-8000-000000000002")
SESSION_A = UUID("40000000-0000-4000-8000-000000000001")
SESSION_B = UUID("40000000-0000-4000-8000-000000000002")
PAST_SESSION = UUID("40000000-0000-4000-8000-000000000003")


def seed(url: str) -> None:
    parsed = make_url(url)
    if (
        os.environ.get("APP_ENV") not in ("local", "test")
        or os.environ.get("DEV_FIXTURE_MODE") != "true"
        or parsed.host not in ("localhost", "127.0.0.1", "::1")
        or parsed.database not in ("anichronicles", "anichronicles_test")
        or parsed.username != "ani_migrator"
        or parsed.drivername != "postgresql+psycopg"
    ):
        raise RuntimeError("Seeds require explicit local/test opt-in and local migration database")
    engine = create_engine(url)
    with engine.begin() as c:
        for account, name in [(A, "Fictional Account A"), (B, "Fictional Account B")]:
            c.execute(
                text("""INSERT INTO ani.profiles(user_id,display_name)
                VALUES (:id,:name) ON CONFLICT (user_id) DO NOTHING"""),
                {"id": account, "name": name},
            )
        titles = [
            (ANIME, None, "The Lantern Orbit", "anime", None, "fixture"),
            (MANGA, None, "Paper Moon Archive", "reading", "manga", "fixture"),
            (MANHWA, None, "Violet Observatory", "reading", "manhwa", "fixture"),
            (MANHUA, None, "Cloud Crane Ledger", "reading", "manhua", "fixture"),
            (PRIVATE_A, A, "A's Private Draft", "reading", "unclassified", "manual"),
            (PRIVATE_B, B, "B's Private Draft", "reading", "unclassified", "manual"),
        ]
        for title, owner, name, medium, reading_type, state in titles:
            c.execute(
                text("""INSERT INTO ani.media_titles
              (id,owner_user_id,display_title,medium,reading_type,metadata_state)
              VALUES (:id,:owner,:name,:medium,:kind,:state) ON CONFLICT (id) DO NOTHING"""),
                dict(
                    id=title, owner=owner, name=name, medium=medium, kind=reading_type, state=state
                ),
            )
        for row in [
            (UNIT, None, "chapter", "12.5", 12500),
            (UNIT_B, B, "chapter", "B-special", 13000),
            (VOLUME, None, "volume", "1", 1000),
        ]:
            uid, owner, kind, label, order = row
            c.execute(
                text("""INSERT INTO ani.media_units
                (id,title_id,owner_user_id,unit_kind,unit_key,display_label,order_key)
                VALUES (:id,:title,:owner,:kind,:label,:label,:order)
                ON CONFLICT (id) DO NOTHING"""),
                dict(id=uid, title=MANHWA, owner=owner, kind=kind, label=label, order=order),
            )
        for entry, account in [(ENTRY_A, A), (ENTRY_B, B)]:
            c.execute(
                text("""INSERT INTO ani.library_entries(id,user_id,title_id,status)
              VALUES (:id,:owner,:title,'active') ON CONFLICT (id) DO NOTHING"""),
                dict(id=entry, owner=account, title=MANHWA),
            )
        for session, account, entry, num, state in [
            (PAST_SESSION, A, ENTRY_A, 1, "completed"),
            (SESSION_A, A, ENTRY_A, 2, "active"),
            (SESSION_B, B, ENTRY_B, 1, "active"),
        ]:
            c.execute(
                text("""INSERT INTO ani.tracking_sessions
                (id,user_id,entry_id,title_id,session_number,status)
                VALUES (:id,:owner,:entry,:title,:num,:state) ON CONFLICT (id) DO NOTHING"""),
                dict(id=session, owner=account, entry=entry, title=MANHWA, num=num, state=state),
            )
    engine.dispose()


if __name__ == "__main__":
    load_dotenv()
    seed(os.environ["MIGRATION_DATABASE_URL"])
    print("Synthetic local development fixtures installed.")
