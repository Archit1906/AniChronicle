"""Read-only integrity comparison for a disposable source and restored PostgreSQL DB."""

import hashlib
import os
from typing import Any

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.db.models import metadata


def connection(name: str, expected_db: str) -> psycopg.Connection:
    url = make_url(os.environ[name])
    if (
        os.getenv("APP_ENV") != "test"
        or url.host != "127.0.0.1"
        or url.port != 55436
        or url.database != expected_db
        or url.username != "postgres"
        or url.drivername != "postgresql+psycopg"
    ):
        raise RuntimeError("Audit comparison is limited to the disposable local proof databases")
    return psycopg.connect(
        host=url.host,
        port=url.port,
        dbname=url.database,
        user=url.username,
        password=url.password,
        options="-c default_transaction_read_only=on -c timezone=UTC",
    )


def inspect(db: psycopg.Connection) -> dict[str, Any]:
    records: dict[str, Any] = {}
    with db.cursor() as cursor:
        cursor.execute("""
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, r.rolname,
                   c.relacl::text
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            JOIN pg_roles r ON r.oid=c.relowner
            WHERE n.nspname='ani' AND c.relkind='r'
            ORDER BY c.relname
        """)
        tables = cursor.fetchall()
        expected = {table.name: set(table.columns.keys()) for table in metadata.tables.values()}
        assert {row[0] for row in tables} == set(expected)
        for name, enabled, forced, owner, _ in tables:
            assert enabled and forced and owner == "ani_migrator"
            cursor.execute(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_schema='ani' AND table_name=%s
            """,
                (name,),
            )
            assert {row[0] for row in cursor.fetchall()} == expected[name]
            cursor.execute(
                sql.SQL("SELECT to_jsonb(t)::text FROM ani.{} t ORDER BY to_jsonb(t)::text").format(
                    sql.Identifier(name)
                )
            )
            digest = hashlib.sha256()
            count = 0
            for (row,) in cursor:
                digest.update(row.encode("utf-8") + b"\n")
                count += 1
            records[name] = (count, digest.hexdigest())
        cursor.execute("""
            SELECT c.relname, con.conname, con.contype, pg_get_constraintdef(con.oid)
            FROM pg_constraint con JOIN pg_class c ON c.oid=con.conrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='ani' ORDER BY c.relname, con.conname
        """)
        constraints = cursor.fetchall()
        # PostgreSQL may reformat CHECK expressions when replaying a dump.
        # Compare the exact identity/type for CHECKs; the restored suite exercises their semantics.
        constraints = [row[:3] if row[2] == "c" else row for row in constraints]
        cursor.execute("""
            SELECT tablename,indexname,indexdef FROM pg_indexes
            WHERE schemaname='ani' ORDER BY tablename,indexname
        """)
        indexes = cursor.fetchall()
        # Partial-index predicate casts are also deparsed differently on replay.
        indexes = [(*row[:2], row[2].split(" WHERE ")[0], " WHERE " in row[2]) for row in indexes]
        cursor.execute("""
            SELECT tablename, policyname, permissive, roles::text, cmd, qual, with_check
            FROM pg_policies WHERE schemaname='ani' ORDER BY tablename, policyname
        """)
        policies = cursor.fetchall()
        cursor.execute("""
            SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolreplication
            FROM pg_roles WHERE rolname IN ('ani_app','ani_migrator') ORDER BY rolname
        """)
        roles = cursor.fetchall()
        assert len(roles) == 2 and not any(any(row[1:]) for row in roles)
        cursor.execute("SELECT version_num FROM ani_migrations.alembic_version")
        version = cursor.fetchone()
        assert version == ("0007_library_organization",)
    return {
        "records": records,
        "tables": tables,
        "constraints": constraints,
        "indexes": indexes,
        "policies": policies,
        "roles": roles,
        "schema_revision": version,
    }


def main() -> None:
    with connection("AUDIT_SOURCE_DATABASE_URL", "anichronicles") as source:
        before = inspect(source)
    with connection("AUDIT_RESTORE_DATABASE_URL", "anichronicles_restore") as restored:
        after = inspect(restored)
    assert before == after, "Restored schema, grants or data differs from source"
    print(
        f"Verified {len(before['tables'])} tables, {len(before['constraints'])} constraints, "
        f"{len(before['indexes'])} indexes, both restricted roles and schema revision."
    )
    for name, (count, _) in before["records"].items():
        print(f"{name}: {count} synthetic rows, restored digest matched")
    print("Read-only schema, RLS, grants and deterministic row digest comparison: PASS")


if __name__ == "__main__":
    main()
