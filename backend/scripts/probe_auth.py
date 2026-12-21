"""Real Supabase Auth + Next gateway smoke; only the disposable local proof stack."""

import os
import secrets
import time
from uuid import UUID, uuid4

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

WEB = "http://127.0.0.1:3304"
API = "http://127.0.0.1:8304"
ORIGIN = {"Origin": WEB, "Sec-Fetch-Site": "same-origin"}
CSRF = ORIGIN | {"X-Ani-CSRF": "1"}


def expect(response: httpx.Response, status: int) -> None:
    if response.status_code != status:
        raise RuntimeError(
            f"Expected HTTP {status}; got {response.status_code} at {response.url.path}"
        )


def profile(client: httpx.Client) -> UUID:
    response = client.get("/api/v1/me")
    if response.status_code == 409:
        assert response.json()["error"]["code"] == "BOOTSTRAP_REQUIRED"
        response = client.post("/api/v1/me/bootstrap", headers=CSRF)
    expect(response, 200)
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-request-id"]
    created = response.json()
    assert created["theme"] == "system" and created["revision"] == 1
    assert client.post("/api/v1/me/bootstrap", headers=CSRF).json() == created
    return UUID(created["user_id"])


def sign_up(client: httpx.Client) -> tuple[str, str]:
    email = f"phase34-{uuid4().hex}@example.com"
    password = secrets.token_urlsafe(24)
    response = client.post(
        "/auth/register", headers=ORIGIN, data={"email": email, "password": password}
    )
    expect(response, 303)
    assert response.headers["location"] == "/account"
    assert any("httponly" in cookie.lower() for cookie in response.headers.get_list("set-cookie"))
    expect(client.get("/account"), 200)
    return email, password


def database_url(name: str, role: str) -> str:
    value = os.environ[name]
    url = make_url(value)
    if (
        url.host != "127.0.0.1"
        or url.port != 55435
        or url.database != "anichronicles"
        or url.username != role
        or url.drivername != "postgresql+psycopg"
    ):
        raise RuntimeError("The proof requires its dedicated disposable PostgreSQL container")
    return value


def verify_db(accounts: tuple[UUID, UUID]) -> None:
    migrator = create_engine(database_url("MIGRATION_DATABASE_URL", "ani_migrator"))
    runtime = create_engine(
        database_url("TEST_DATABASE_URL", "ani_app"), pool_size=1, max_overflow=0
    )
    administrator = create_engine(database_url("TEST_ADMIN_DATABASE_URL", "postgres"))
    shared = uuid4()
    entries = (uuid4(), uuid4())
    titles = (uuid4(), uuid4())
    try:
        with administrator.begin() as db:
            for account in accounts:
                assert (
                    db.scalar(text("SELECT id FROM auth.users WHERE id=:id"), {"id": account})
                    == account
                )
            for role in ("anon", "authenticated", "service_role"):
                assert not db.scalar(
                    text("SELECT has_schema_privilege(:role, 'ani', 'USAGE')"), {"role": role}
                )
        with migrator.begin() as db:
            db.execute(
                text("""
                INSERT INTO ani.media_titles(id,display_title,medium,metadata_state)
                VALUES (:id,'Fictional shared proof title','anime','fixture')
            """),
                {"id": shared},
            )
            try:
                with db.begin_nested():
                    db.execute(
                        text(
                            "INSERT INTO ani.profiles(user_id,display_name) VALUES (:id,'Orphan')"
                        ),
                        {"id": uuid4()},
                    )
            except DBAPIError:
                pass
            else:
                raise RuntimeError("Auth subject foreign key did not reject an orphan")
        for account, entry, title in zip(accounts, entries, titles, strict=True):
            with runtime.begin() as db:
                assert db.scalar(text("SELECT current_user")) == "ani_app"
                db.execute(
                    text("SELECT set_config('ani.user_id', :id, true)"), {"id": str(account)}
                )
                db.execute(
                    text("""
                    INSERT INTO ani.media_titles(id,owner_user_id,display_title,medium)
                    VALUES (:title,:owner,'Fictional private proof title','anime')
                """),
                    {"title": title, "owner": account},
                )
                db.execute(
                    text("""
                    INSERT INTO ani.library_entries(id,user_id,title_id)
                    VALUES (:entry,:owner,:shared)
                """),
                    {"entry": entry, "owner": account, "shared": shared},
                )
        for index, account in enumerate(accounts):
            with runtime.begin() as db:
                assert db.scalar(text("SELECT ani.account_id()")) is None
                db.execute(
                    text("SELECT set_config('ani.user_id', :id, true)"), {"id": str(account)}
                )
                assert db.scalar(text("SELECT id FROM ani.library_entries")) == entries[index]
                visible = set(db.scalars(text("SELECT id FROM ani.media_titles")))
                assert (
                    shared in visible
                    and titles[index] in visible
                    and titles[1 - index] not in visible
                )
                assert (
                    db.execute(
                        text("UPDATE ani.library_entries SET favorite=true WHERE id=:id"),
                        {"id": entries[1 - index]},
                    ).rowcount
                    == 0
                )
            with runtime.connect() as db:
                assert db.scalar(text("SELECT ani.account_id()")) is None
                assert db.scalar(text("SELECT count(*) FROM ani.profiles")) == 0
        print(
            "Real Auth user foreign keys, shared catalogue, private reads/writes, "
            "role denial and pool isolation: PASS"
        )
    finally:
        migrator.dispose()
        runtime.dispose()
        administrator.dispose()


def main() -> None:
    if os.environ.get("ANI_RUN_AUTH_PROOF") != "true" or os.environ.get("APP_ENV") not in (
        "local",
        "test",
    ):
        raise RuntimeError("Explicit local proof opt-in is required")
    with (
        httpx.Client(base_url=WEB, follow_redirects=False, timeout=15, trust_env=False) as a,
        httpx.Client(base_url=WEB, follow_redirects=False, timeout=15, trust_env=False) as b,
    ):
        expect(a.get("/api/v1/me"), 401)
        assert a.get("/account").status_code in (303, 307)
        expect(a.get("/api/v1/dev/metadata/search"), 404)
        credential = sign_up(a)
        sign_up(b)
        first, second = profile(a), profile(b)
        assert first != second
        print("Two real registrations, protected pages and idempotent profile bootstrap: PASS")
        expect(
            a.post("/api/v1/me/bootstrap", headers=CSRF | {"Origin": "https://invalid.example"}),
            403,
        )
        expect(a.post("/api/v1/me/bootstrap", headers=CSRF, json={"user_id": str(second)}), 422)
        assert profile(a) == first and profile(b) == second
        callback = a.get("/auth/callback?code=invalid&next=https://invalid.example")
        expect(callback, 303)
        assert callback.headers["location"] == "/login?status=failed"
        print("Gateway CSRF, route allowlist, unsafe redirect and ownership input: PASS")
        # Force a refresh through ordinary SSR after the test issuer's short JWT lifetime.
        cookies_before = {cookie.name: cookie.value for cookie in a.cookies.jar}
        expect(a.get("/account"), 200)
        cookies_after = {cookie.name: cookie.value for cookie in a.cookies.jar}
        if cookies_after == cookies_before:
            time.sleep(65)
            expect(a.get("/account"), 200)
            cookies_after = {cookie.name: cookie.value for cookie in a.cookies.jar}
        assert cookies_after != cookies_before and profile(a) == first
        print("Real SSR session refresh: PASS")
        expect(a.post("/auth/logout", headers=ORIGIN), 303)
        expect(a.get("/api/v1/me"), 401)
        assert a.get("/account").status_code in (303, 307)
        logged_in = a.post(
            "/auth/login", headers=ORIGIN, data={"email": credential[0], "password": credential[1]}
        )
        expect(logged_in, 303)
        assert logged_in.headers["location"] == "/account" and profile(a) == first
        assert profile(b) == second
        print("Real password login, local logout, independent sessions: PASS")
        with httpx.Client(base_url=API, trust_env=False, timeout=10) as backend:
            expect(backend.get("/v1/me", headers={"Authorization": "Bearer forged.jwt.value"}), 401)
        verify_db((first, second))
        expect(a.post("/auth/logout", headers=ORIGIN), 303)
        expect(b.post("/auth/logout", headers=ORIGIN), 303)


if __name__ == "__main__":
    main()
