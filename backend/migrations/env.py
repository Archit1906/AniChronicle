import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, make_url, pool, text

from app.db.models import metadata

load_dotenv()
url = os.environ.get("MIGRATION_DATABASE_URL")
if not url or not url.startswith("postgresql+psycopg://"):
    raise RuntimeError("Explicit PostgreSQL MIGRATION_DATABASE_URL required")
if make_url(url).username != "ani_migrator":
    raise RuntimeError("Migrations require the separate ani_migrator role")


def include_domain_schema(name: str | None, type_: str, parent_names: dict) -> bool:
    # Autogeneration checks must not inspect or propose deleting managed Auth schemas.
    return name == "ani" if type_ == "schema" else True


def include_domain_object(obj, name: str | None, type_: str, reflected: bool, compare_to) -> bool:
    # The separately provisioned managed Auth FK is intentionally absent from the
    # portable model. Ignore only the exact verified constraint, not other drift.
    if (
        type_ == "foreign_key_constraint"
        and reflected
        and compare_to is None
        and name == "fk_profiles_auth_user"
        and obj.table.schema == "ani"
        and obj.table.name == "profiles"
        and list(obj.column_keys) == ["user_id"]
        and [element.target_fullname for element in obj.elements] == ["auth.users.id"]
        and obj.ondelete == "RESTRICT"
    ):
        return False
    return True


# Never fall back to runtime credentials and never print credentials.
if context.is_offline_mode():
    context.configure(
        url=url,
        target_metadata=metadata,
        literal_binds=True,
        include_schemas=True,
        include_name=include_domain_schema,
        include_object=include_domain_object,
        version_table_schema="ani_migrations",
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    with engine.connect() as conn:
        with conn.begin():
            if (
                conn.scalar(
                    text("""
                SELECT current_user = 'ani_migrator' AND NOT rolsuper AND NOT rolbypassrls
                  AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolreplication
                FROM pg_roles WHERE rolname = current_user
            """)
                )
                is not True
            ):
                raise RuntimeError("Migrations require the restricted ani_migrator role")
        context.configure(
            connection=conn,
            target_metadata=metadata,
            include_schemas=True,
            include_name=include_domain_schema,
            include_object=include_domain_object,
            version_table_schema="ani_migrations",
        )
        with context.begin_transaction():
            context.run_migrations()
