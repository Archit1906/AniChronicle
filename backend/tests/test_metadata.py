import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import app
from app.modules.catalogue.providers.base import (
    FeatureUnavailable,
    InvalidIdentity,
    MalformedResponse,
    ProviderDisabled,
    ProviderError,
    ProviderThrottled,
    TitleNotFound,
)
from app.modules.catalogue.providers.fixture import FixtureProvider
from app.modules.catalogue.providers.models import (
    MediaKind,
    PageRequest,
    SearchRequest,
    SourceIdentity,
)
from app.modules.catalogue.providers.registry import build_provider, get_provider
from app.modules.catalogue.providers.wikidata import AGENT, WikidataProvider, WikiTransport


def settings(**kw):
    return Settings(_env_file=None, **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"app_env": "local", "metadata_provider": "wikidata"},
        {"app_env": "test", "metadata_provider": "wikidata", "metadata_live_enabled": True},
        {"app_env": "local", "metadata_live_enabled": True, "metadata_provider": "none"},
        {
            "app_env": "local",
            "metadata_provider": "fixture",
            "metadata_live_enabled": True,
            "dev_fixture_mode": True,
        },
        {
            "app_env": "local",
            "metadata_provider": "wikidata",
            "metadata_live_enabled": True,
            "dev_fixture_mode": True,
        },
        {"app_env": "preview", "metadata_provider": "wikidata", "metadata_live_enabled": True},
        {"app_env": "production", "metadata_provider": "fixture", "dev_fixture_mode": True},
        {"app_env": "local", "metadata_provider": "anilist"},
    ],
)
def test_policy_denies(kw):
    with pytest.raises(ValidationError):
        settings(**kw)


def test_policy_explicit_selection():
    default = build_provider(settings(metadata_provider="none", metadata_live_enabled=False))
    assert not default.capabilities().search
    fixture = build_provider(
        settings(metadata_provider="fixture", dev_fixture_mode=True, metadata_live_enabled=False)
    )
    assert fixture.capabilities().provider == "fixture"
    live = build_provider(
        settings(
            app_env="local",
            metadata_provider="wikidata",
            dev_fixture_mode=False,
            metadata_live_enabled=True,
        )
    )
    assert live.capabilities().network


async def test_disabled_and_fixture():
    disabled = build_provider(settings(metadata_provider="none", metadata_live_enabled=False))
    with pytest.raises(ProviderDisabled):
        await disabled.search(SearchRequest(query="Lantern"))
    provider = FixtureProvider()
    page = await provider.search(SearchRequest(query="Lantern Orbit", limit=2))
    assert page.next_offset == 2
    other = await provider.search(SearchRequest(query="Lantern Orbit", offset=2, limit=2))
    assert other.next_offset is None
    same_named = [t for t in (*page.items, *other.items) if t.display_title == "Lantern Orbit"]
    assert {t.identity.source_type for t in same_named} == {MediaKind.ANIME, MediaKind.MANGA}
    assert len({t.identity.source_id for t in same_named}) == 2
    manga = next(t for t in same_named if t.identity.source_type == MediaKind.MANGA)
    units = await provider.list_units(manga.identity, PageRequest())
    assert [u.display_label for u in units.items if u.kind == "chapter"] == [
        "0",
        "1",
        "12",
        "12.5",
        "Bonus 1",
    ]
    assert any(u.kind == "volume" for u in units.items)
    assert manga.chapter_total is None and not units.complete_list
    assert (await provider.list_related(manga.identity, PageRequest())).items
    with pytest.raises(FeatureUnavailable):
        await provider.list_upcoming_releases(PageRequest())


def claim(value, rank="normal", **kw):
    return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}, **kw}


def entity(qid, *classes, **claims):
    return {
        "id": qid,
        "labels": {"en": {"value": "Shared name"}},
        "aliases": {"en": [{"value": "Other name"}, {"value": "Other name"}]},
        "claims": {"P31": [claim({"id": c}) for c in classes], **claims},
        "lastrevid": 12,
    }


def make_provider(handler):
    return WikidataProvider(WikiTransport(httpx.MockTransport(handler), min_interval=0))


def ident(qid, kind=MediaKind.ANIME, provider="wikidata"):
    return SourceIdentity(provider=provider, source_type=kind, source_id=qid)


async def test_wikidata_normalization_and_cache():
    entities = {
        "Q1": entity("Q1", "Q63952888", P1113=[claim({"amount": "+12", "unit": "1"})]),
        "Q2": entity("Q2", "Q21198342"),
        "Q3": entity("Q3", "Q74262765"),
        "Q4": entity("Q4", "Q137637896"),
        "Q5": entity("Q5", "Q63952888", "Q21198342"),
        "Q6": entity("Q6", "Q5"),
        "Q7": entity("Q7", "Q63952888", "Q20650540"),
    }
    requests = []

    def handler(req):
        requests.append(req)
        assert req.url.host == "www.wikidata.org"
        assert req.headers["User-Agent"] == AGENT
        assert req.url.params["maxlag"] == "5"
        if req.url.params["action"] == "wbsearchentities":
            return httpx.Response(
                200, json={"search": [{"id": q} for q in entities], "search-continue": 10}
            )
        assert req.url.params["ids"] == "|".join(entities)
        return httpx.Response(200, json={"entities": entities})

    provider = make_provider(handler)
    request = SearchRequest(query="Shared name")
    results = await provider.search(request)
    assert results.partial_coverage and results.next_offset == 10
    assert [t.identity.source_type for t in results.items] == [
        MediaKind.ANIME,
        MediaKind.MANGA,
        MediaKind.MANHWA,
        MediaKind.MANHUA,
    ]
    anime = results.items[0]
    assert anime.reported_episode_count == 12 and anime.episode_total is None
    assert anime.aliases == ("Other name",) and anime.cover_url is None
    assert anime.provenance.classification_evidence == ("P31:Q63952888",)
    assert anime.provenance.license == "CC0-1.0"
    assert await provider.search(request) == results
    assert await provider.get_title(ident("Q1")) == anime
    assert len(requests) == 2
    with pytest.raises(TitleNotFound):
        await provider.get_title(ident("Q1", MediaKind.MANGA))
    with pytest.raises(InvalidIdentity):
        await provider.get_title(ident("not-a-qid"))
    for feature in (provider.list_units, provider.list_related):
        with pytest.raises(FeatureUnavailable):
            await feature(anime.identity, PageRequest())
    with pytest.raises(FeatureUnavailable):
        await provider.list_upcoming_releases(PageRequest())


async def test_filter_and_unknown_counts():
    def handler(req):
        if req.url.params["action"] == "wbsearchentities":
            assert req.url.params["continue"] == "40"
            return httpx.Response(
                200, json={"search": [{"id": "Q1"}, {"id": "Q2"}], "search-continue": 41}
            )
        return httpx.Response(
            200,
            json={
                "entities": {
                    "Q1": entity(
                        "Q1",
                        "Q63952888",
                        P1113=[
                            claim({"amount": "+12", "unit": "1"}),
                            claim({"amount": "+13", "unit": "1"}),
                        ],
                        P577=[
                            claim({"time": "+2020-01-01T00:00:00Z", "precision": 9}),
                            claim({"time": "+2021-01-01T00:00:00Z", "precision": 9}),
                        ],
                    ),
                    "Q2": entity("Q2", "Q21198342"),
                }
            },
        )

    provider = make_provider(handler)
    result = await provider.search(
        SearchRequest(query="Shared", media_type=MediaKind.ANIME, offset=40)
    )
    assert len(result.items) == 1 and result.next_offset is None
    assert result.items[0].reported_episode_count is None
    assert result.items[0].release_year is None


@pytest.mark.parametrize(
    "response,error",
    [
        (httpx.Response(429, headers={"Retry-After": "30"}), ProviderThrottled),
        (httpx.Response(200, json={"error": {"code": "maxlag", "lag": 7}}), ProviderThrottled),
        (httpx.Response(503, headers={"Retry-After": "9"}), ProviderThrottled),
        (httpx.Response(301, headers={"Location": "https://example.com"}), ProviderError),
        (httpx.Response(200, text="not json"), MalformedResponse),
        (httpx.Response(200, json=[]), MalformedResponse),
    ],
)
async def test_transport_failure_and_cooldown(response, error):
    count = 0

    def handler(req):
        nonlocal count
        count += 1
        return response

    provider = make_provider(handler)
    with pytest.raises(error) as first:
        await provider.search(SearchRequest(query="Shared"))
    assert first.value.retry_after >= 1
    with pytest.raises(ProviderError):
        await provider.search(SearchRequest(query="Other"))
    assert count == 1


async def test_network_failure():
    def handler(req):
        raise httpx.ConnectError("private upstream details", request=req)

    provider = make_provider(handler)
    with pytest.raises(ProviderError) as error:
        await provider.search(SearchRequest(query="Shared"))
    assert "private upstream" not in str(error.value)


@pytest.mark.parametrize(
    "raw,error",
    [
        ({}, MalformedResponse),
        ({"entities": {}}, MalformedResponse),
        ({"entities": {"Q1": {"id": "Q1", "missing": ""}}}, TitleNotFound),
        ({"entities": {"Q1": {"id": "Q2"}}}, TitleNotFound),
    ],
)
async def test_bad_or_missing_entity(raw, error):
    provider = make_provider(lambda r: httpx.Response(200, json=raw))
    with pytest.raises(error):
        await provider.get_title(ident("Q1"))


def test_dev_routes_and_public_capabilities():
    disabled = build_provider(settings(metadata_provider="none", metadata_live_enabled=False))
    try:
        app.dependency_overrides[get_provider] = lambda: disabled
        with TestClient(app) as client:
            assert client.get("/v1/dev/metadata/provider").json()["provider"] == "none"
            failed = client.get("/v1/dev/metadata/search?q=Lantern")
            assert failed.status_code == 503
            assert failed.json()["error"]["code"] == "PROVIDER_DISABLED"
            assert not any(client.get("/v1/capabilities").json().values())
        app.dependency_overrides[get_provider] = FixtureProvider
        with TestClient(app) as client:
            url = "/v1/dev/metadata"
            assert client.get(f"{url}/provider").json()["provider"] == "fixture"
            result = client.get(f"{url}/search?q=Lantern&media_type=manga")
            assert result.status_code == 200 and len(result.json()["items"]) == 1
            assert client.get(f"{url}/search?q=Lantern&limit=11").status_code == 422
            assert client.get(f"{url}/search?q=%20%20").status_code == 422
            assert client.get(f"{url}/titles/fixture/anime/lantern-s1").status_code == 200
            assert client.get(f"{url}/titles/fixture/manga/lantern-s1").status_code == 404
            assert client.get(f"{url}/releases").status_code == 501
    finally:
        app.dependency_overrides.clear()
