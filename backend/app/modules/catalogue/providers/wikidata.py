"""Bounded CC0 structured metadata only; no scraped pages, images or external IDs."""

import asyncio
import hashlib
import json
import math
import random
import re
import time
from collections import OrderedDict
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, NoReturn, TypeVar

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .base import (
    InvalidIdentity,
    MalformedResponse,
    ProviderError,
    ProviderThrottled,
    TitleNotFound,
    UnsupportedFeatures,
)
from .models import (
    MediaKind,
    NormalizedTitle,
    Provenance,
    ProviderCapabilities,
    SearchPage,
    SearchRequest,
    SourceIdentity,
)

API_URL = "https://www.wikidata.org/w/api.php"
AGENT = "AniChronicles/0.1 (https://github.com/Archit1906/AniChronicle)"
CACHE_TTL = 300
MAX_RESPONSE_BYTES = 2_000_000
QID = re.compile(r"Q[1-9][0-9]{0,15}\Z")
# Explicit reviewed direct P31 classes, not free-text guesses.
CLASSES = {
    "Q63952888": (MediaKind.ANIME, "TV"),
    "Q11086742": (MediaKind.ANIME, "TV"),
    "Q20650540": (MediaKind.ANIME, "movie"),
    "Q113671041": (MediaKind.ANIME, "ONA"),
    "Q21198342": (MediaKind.MANGA, "series"),
    "Q74262765": (MediaKind.MANHWA, "series"),
    "Q562214": (MediaKind.MANHWA, None),
    "Q137637896": (MediaKind.MANHUA, "series"),
    "Q754669": (MediaKind.MANHUA, None),
}
COUNTRIES = {"Q17": "JP", "Q884": "KR", "Q148": "CN", "Q865": "TW"}


class SearchHit(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str


class WikiSearch(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    search: list[SearchHit]
    continuation: int | None = None

    @classmethod
    def from_response(cls, payload: dict[str, Any]) -> "WikiSearch":
        # Preserve opaque upstream continuation only as a bounded integer.
        return cls.model_validate(
            {"search": payload.get("search"), "continuation": payload.get("search-continue")}
        )


class WikiEntity(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    type: str = "item"
    labels: dict[str, dict[str, Any]] = Field(default_factory=dict)
    aliases: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    descriptions: dict[str, dict[str, Any]] = Field(default_factory=dict)
    claims: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    lastrevid: int | None = None


class WikiEntities(BaseModel):
    model_config = ConfigDict(extra="ignore")
    entities: dict[str, dict[str, Any]]


def _retry_seconds(value: str | None) -> int | None:
    if not value:
        return None
    try:
        if value.isdigit():
            return max(1, int(value))
        dt = parsedate_to_datetime(value)
        return max(1, math.ceil((dt - datetime.now(UTC)).total_seconds()))
    except (TypeError, ValueError, OverflowError):
        return None


class WikiTransport:
    """Serial requests, pacing, bounded response, cooldown, no automatic retries."""

    def __init__(
        self, transport: httpx.AsyncBaseTransport | None = None, min_interval: float = 1.0
    ) -> None:
        self._transport = transport
        self._interval = min_interval
        self._lock = asyncio.Lock()
        self._last_request = -math.inf
        self._blocked_until = 0.0
        self._failures = 0
        self._throttled = False

    def _fail(self, error: ProviderError, retry_after: int | None = None) -> NoReturn:
        self._failures += 1
        fallback = min(60, 2 ** min(self._failures, 6)) + random.random()
        wait = max(fallback, retry_after or 0)
        self._blocked_until = time.monotonic() + wait
        self._throttled = isinstance(error, ProviderThrottled)
        error.retry_after = math.ceil(wait)
        raise error

    async def get(self, params: dict[str, str | int]) -> dict[str, Any]:
        # Only this constant HTTPS endpoint; no arbitrary URL/redirect or client cookies.
        if params.get("action") not in {"wbsearchentities", "wbgetentities"}:
            raise ValueError("Unsupported Wikidata action")
        async with self._lock:
            now = time.monotonic()
            if now < self._blocked_until:
                err = ProviderThrottled if self._throttled else ProviderError
                raise err(retry_after=math.ceil(self._blocked_until - now))
            await asyncio.sleep(max(0.0, self._interval - (now - self._last_request)))
            self._last_request = time.monotonic()
            try:
                async with asyncio.timeout(12):
                    async with httpx.AsyncClient(
                        transport=self._transport,
                        headers={"User-Agent": AGENT, "Accept": "application/json"},
                        timeout=httpx.Timeout(8.0, connect=5.0),
                        follow_redirects=False,
                    ) as client:
                        async with client.stream(
                            "GET",
                            API_URL,
                            params={
                                **params,
                                "format": "json",
                                "maxlag": 5,
                            },
                        ) as response:
                            retry = _retry_seconds(response.headers.get("Retry-After"))
                            if response.status_code == 429:
                                self._fail(ProviderThrottled(), retry)
                            if response.status_code == 503 and retry is not None:
                                self._fail(ProviderThrottled(), retry)
                            if response.status_code != 200:
                                self._fail(ProviderError(), retry)
                            data = bytearray()
                            async for chunk in response.aiter_bytes():
                                data.extend(chunk)
                                if len(data) > MAX_RESPONSE_BYTES:
                                    self._fail(MalformedResponse())
                payload = json.loads(data)
            except (httpx.HTTPError, TimeoutError):
                self._fail(ProviderError())
            except (ValueError, UnicodeError):
                self._fail(MalformedResponse())
            if not isinstance(payload, dict):
                self._fail(MalformedResponse())
            error = payload.get("error")
            if isinstance(error, dict):
                if error.get("code") in {"maxlag", "ratelimited"}:
                    self._fail(ProviderThrottled(), _retry_seconds(str(error.get("lag", ""))))
                self._fail(ProviderError())
            self._failures = 0
            return payload


def _text(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and 0 < len(value.strip()) <= 300 else None


def _label(labels: dict[str, dict[str, Any]], language: str) -> str | None:
    return _text(labels.get(language, {}).get("value"))


def _snaks(entity: WikiEntity, prop: str, *, unqualified: bool = False) -> list[Any]:
    """Use non-deprecated statements; prefer preferred rank if present."""
    statements = [
        s
        for s in entity.claims.get(prop, [])
        if s.get("rank") != "deprecated" and (not unqualified or not s.get("qualifiers"))
    ]
    preferred = [s for s in statements if s.get("rank") == "preferred"]
    values = []
    for claim in preferred or statements:
        snak = claim.get("mainsnak")
        if not isinstance(snak, dict) or snak.get("snaktype") != "value":
            continue
        datavalue = snak.get("datavalue")
        if isinstance(datavalue, dict):
            values.append(datavalue.get("value"))
    return values


def _ids(values: list[Any]) -> set[str]:
    return {
        v["id"]
        for v in values
        if isinstance(v, dict) and isinstance(v.get("id"), str) and QID.fullmatch(v["id"])
    }


def normalize(entity: WikiEntity) -> NormalizedTitle | None:
    if entity.type != "item" or not QID.fullmatch(entity.id) or entity.id in CLASSES:
        return None
    # Check all non-deprecated direct P31 ranks for ambiguity, even when preferred.
    all_types = set()
    for claim in entity.claims.get("P31", []):
        if claim.get("rank") == "deprecated":
            continue
        snak = claim.get("mainsnak")
        if not isinstance(snak, dict) or snak.get("snaktype") != "value":
            continue
        value = snak.get("datavalue")
        if isinstance(value, dict):
            all_types.update(_ids([value.get("value")]))
    matched = sorted(all_types.intersection(CLASSES))
    kinds = {CLASSES[q][0] for q in matched}
    if len(kinds) != 1:
        return None
    kind = kinds.pop()
    formats = {CLASSES[q][1] for q in matched if CLASSES[q][1] is not None}
    # Multiple media or conflicting formats signal a potentially conflated record.
    if len(formats) > 1:
        return None
    original_lang = {"anime": "ja", "manga": "ja", "manhwa": "ko", "manhua": "zh"}[kind.value]
    original_title = _label(entity.labels, original_lang)
    title = _label(entity.labels, "en") or original_title
    if title is None:
        return None
    aliases: list[str] = []
    for lang in ("en", original_lang):
        for row in entity.aliases.get(lang, []):
            alias = _text(row.get("value"))
            if alias and alias != title and alias not in aliases and len(aliases) < 20:
                aliases.append(alias)
    country_ids = _ids(_snaks(entity, "P495", unqualified=True))
    country = COUNTRIES.get(next(iter(country_ids))) if len(country_ids) == 1 else None

    # P577: single consistent unqualified year-or-better precision.
    def extract_year(record: Any) -> int | None:
        if not isinstance(record, dict):
            return None
        raw, precision = record.get("time"), record.get("precision")
        if (
            not isinstance(raw, str)
            or not re.match(r"^\+\d{4}-", raw)
            or not isinstance(precision, int)
            or precision < 9
        ):
            return None
        year = int(raw[1:5])
        return year if 1 <= year <= 9999 else None

    years = {extract_year(record) for record in _snaks(entity, "P577", unqualified=True)}
    release_year = next(iter(years)) if len(years) == 1 else None
    reported = None
    if kind == MediaKind.ANIME:
        counts = _snaks(entity, "P1113", unqualified=True)
        # A count may describe aired episodes, not a final total. Keep it separate.
        if counts and all(
            isinstance(c, dict)
            and c.get("unit") == "1"
            and isinstance(c.get("amount"), str)
            and re.fullmatch(r"\+?\d{1,7}", c["amount"])
            for c in counts
        ):
            possible = {int(c["amount"]) for c in counts}
            if len(possible) == 1 and 0 <= next(iter(possible)) <= 1_000_000:
                reported = possible.pop()
    return NormalizedTitle(
        identity=SourceIdentity(provider="wikidata", source_type=kind, source_id=entity.id),
        display_title=title,
        original_title=original_title if original_title != title else None,
        aliases=tuple(aliases),
        short_description=_label(entity.descriptions, "en"),
        origin_country=country,
        format=next(iter(formats)) if formats else None,
        release_year=release_year,
        reported_episode_count=reported,
        provenance=Provenance(
            source_url=f"https://www.wikidata.org/wiki/{entity.id}",
            attribution="Wikidata (CC0 structured data)",
            license="CC0-1.0",
            retrieved_at=datetime.now(UTC),
            source_revision=entity.lastrevid,
            classification_evidence=tuple(f"P31:{q}" for q in matched),
        ),
    )


T = TypeVar("T")


class WikidataProvider(UnsupportedFeatures):
    def __init__(self, transport: WikiTransport | None = None) -> None:
        self.transport = transport or WikiTransport()
        # Store normalized data only, not raw payloads; search keys are hashed.
        self._search_cache: OrderedDict[str, tuple[float, SearchPage]] = OrderedDict()
        self._detail_cache: OrderedDict[str, tuple[float, NormalizedTitle]] = OrderedDict()
        self._lock = asyncio.Lock()

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider="wikidata",
            media_types=tuple(kind for kind in MediaKind if kind != MediaKind.UNCLASSIFIED),
            search=True,
            detail=True,
            reported_episode_counts=True,
            network=True,
            partial_coverage=True,
            attribution="Wikidata (CC0 structured data)",
            cache_ttl_seconds=CACHE_TTL,
            retention="Normalized transient in-process cache only; no stored source payloads",
        )

    @staticmethod
    def _cached(cache: OrderedDict[str, tuple[float, T]], key: str) -> T | None:
        value = cache.get(key)
        if value is not None and value[0] > time.monotonic():
            cache.move_to_end(key)
            return value[1]
        cache.pop(key, None)
        return None

    @staticmethod
    def _save(cache: OrderedDict[str, tuple[float, T]], key: str, value: T) -> None:
        cache[key] = (time.monotonic() + CACHE_TTL, value)
        cache.move_to_end(key)
        while len(cache) > 128:
            cache.popitem(last=False)

    async def _entities(self, ids: list[str]) -> dict[str, NormalizedTitle]:
        if not ids:
            return {}
        payload = await self.transport.get(
            {
                "action": "wbgetentities",
                "ids": "|".join(ids),
                "props": "labels|aliases|descriptions|claims|info",
                "languages": "en|ja|ko|zh",
            }
        )
        try:
            result = WikiEntities.model_validate(payload)
            normalized = {}
            for q in ids:
                raw = result.entities.get(q)
                if raw is None:
                    # An absent key is a malformed response, not a missing match.
                    raise MalformedResponse()
                if "missing" in raw:
                    continue
                item = WikiEntity.model_validate(raw)
                if item.id != q:  # Reject redirects rather than merging identities.
                    continue
                candidate = normalize(item)
                if candidate is not None:
                    normalized[q] = candidate
                    self._save(self._detail_cache, q, candidate)
            return normalized
        except ValidationError as exc:
            raise MalformedResponse() from exc

    async def search(self, request: SearchRequest) -> SearchPage:
        key = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
        async with self._lock:
            cached = self._cached(self._search_cache, key)
            if cached is not None:
                return cached
            payload = await self.transport.get(
                {
                    "action": "wbsearchentities",
                    "search": request.query,
                    "language": "en",
                    "uselang": "en",
                    "type": "item",
                    "limit": request.limit,
                    "continue": request.offset,
                }
            )
            try:
                hits = WikiSearch.from_response(payload)
            except ValidationError as exc:
                raise MalformedResponse() from exc
            ids = list(dict.fromkeys(h.id for h in hits.search if QID.fullmatch(h.id)))
            if len(ids) > request.limit:
                raise MalformedResponse()
            data = await self._entities(ids)
            items = tuple(
                data[q]
                for q in ids
                if q in data
                and (
                    request.media_type is None or data[q].identity.source_type == request.media_type
                )
            )
            nxt = hits.continuation
            result = SearchPage(
                items=items,
                next_offset=nxt if nxt is not None and request.offset < nxt <= 40 else None,
            )
            self._save(self._search_cache, key, result)
            return result

    async def get_title(self, identity: SourceIdentity) -> NormalizedTitle:
        if identity.provider != "wikidata" or not QID.fullmatch(identity.source_id):
            raise InvalidIdentity()
        async with self._lock:
            candidate = self._cached(self._detail_cache, identity.source_id)
            if candidate is None:
                data = await self._entities([identity.source_id])
                candidate = data.get(identity.source_id)
            if candidate is None or candidate.identity != identity:
                raise TitleNotFound()
            return candidate
