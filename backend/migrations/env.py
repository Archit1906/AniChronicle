import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, pool

from app.db.models import metadata

load_dotenv()
url = os.environ.get("MIGRATION_DATABASE_URL")
if not url or not url.startswith("postgresql+psycopg://"):
    raise RuntimeError("Explicit PostgreSQL MIGRATION_DATABASE_URL required")
# Never fall back to runtime credentials and never print credentials.
if context.is_offline_mode():
    context.configure(
        url=url,
        target_metadata=metadata,
        literal_binds=True,
        include_schemas=True,
        version_table_schema="ani_migrations",
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(
            connection=conn,
            target_metadata=metadata,
            include_schemas=True,
            version_table_schema="ani_migrations",
        )
        with context.begin_transaction():
            context.run_migrations()
