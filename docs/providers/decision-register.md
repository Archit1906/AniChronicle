# Metadata provider decision register — Phase 3.3

Review date: 21 December 2026. Scope: local engineering proof only, not an
approved hosted catalogue or full automatic tracker. No paid plan, key,
scraping, user-account access, imagery, raw dataset retention or AI dependency.

## Decisions

| Candidate | Rights and availability evidence | Coverage expectation | Decision |
|---|---|---|---|
| Wikidata | Structured data in main/property namespace CC0; supported Action API; follow Wikimedia request etiquette | Direct, explicitly classified items for all four kinds, uneven metadata and incomplete search | GO — limited local development only |
| MyAnimeList | Official v2 reference and API agreement were inaccessible during Phase 3.3.1 review; secondary client documentation supports a provisional offline contract only | Potential anime/manga search and detail | PENDING — live disabled; original synthetic responses only |
| AniList | Published API terms prohibit competing anime/manga trackers | Attractive anime/manga coverage does not override terms | NO-GO unless explicit written authorization changes the decision |
| Jikan | Maintainer announced shutdown of public API effective 1 October 2026; self-hosting does not establish upstream data rights | Anime/manga; availability and permission insufficient | NO-GO for public service |
| Kitsu | API documentation exists; tracker use, retention permission and current service coverage not established by this review | Possible anime/manga; other kinds unverified | PENDING, disabled |
| TMDB | Non-commercial developer API available with attribution and credentials; terms and key needed before integration | Film/TV, not a complete reading catalogue | PENDING, disabled |
| Manual entries | Owner-created metadata; private by default, no third-party content import | All four types; works without third-party service | Planned fallback, not yet an implemented user flow |
| Synthetic fixtures | Original fictional data only | Four kinds and edge cases; not real catalogue | GO local/test only, separate explicit flag |
| None | No external dependency | No remote discovery | Default |

Recheck provider terms and eligible usage before hosting, expanding fields,
adding a new provider, exporting source data, adding imagery or persisting
provider content. The owner has not authorized spending or commercial APIs.

### Sources inspected

- Wikidata licensing: https://www.wikidata.org/wiki/Wikidata:Licensing
- Wikidata developer access: https://www.wikidata.org/wiki/Wikidata:For_developers
- Action API search/discovery: https://www.mediawiki.org/wiki/API:Search_and_discovery
- API etiquette: https://www.mediawiki.org/wiki/API:Etiquette
- Wikimedia User-Agent policy: https://foundation.wikimedia.org/wiki/User-Agent_policy
- P1113 meaning: https://www.wikidata.org/wiki/Help:P1113
- AniList API terms: https://docs.anilist.co/guide/terms-of-use
- Jikan public API shutdown notice: https://github.com/jikan-me/jikan-rest/issues/613
- Kitsu API docs: https://hummingbird-me.github.io/api-docs/
- TMDB terms/FAQ: https://developer.themoviedb.org/docs/faq

## MyAnimeList permission review — Phase 3.3.1

Review date: 21 December 2026. Both the official API reference and developer
agreement could not be opened by the research tool. The agreement's effective
terms and any release-approval process could therefore not be verified.
Secondary technical documentation describes GET `/anime`, `/anime/{id}`,
`/manga`, `/manga/{id}`, the Client ID header, `q`, `limit`, `offset`, and `fields`.
These inform synthetic fixtures only; actual endpoint behavior, allowed fields,
classification and rights require verification against official materials.

| Intended usage | Verified permission | Decision/restriction |
|---|---|---|
| Retrieve/display anime and manga metadata | Unverified | Synthetic fixtures only |
| Independent personal tracking lists | Unverified | No MAL dependency in tracking or account flows |
| Store external identifiers | Unverified | Transient synthetic identities only; no database import |
| Cache metadata | Unverified | Zero MAL retention/cache; no raw payload persistence |
| Display cover images/artwork | Unverified | No image requests or references returned |
| Attribute metadata | Requirements unverified | Synthetic provenance explicitly labeled; live attribution pending |

**Decision: PENDING.** `MAL_API_ENABLED=false` is mandatory at runtime, and
switching it to true fails configuration validation. Test-only HTTP mocks use
fictional data and Client IDs. No live requests, credentials, cached MAL records,
imagery, OAuth or write operations were used. Approved existing Wikidata opt-in
is unchanged. Do not infer permission from technical access or possession of a
Client ID. Reopen the official materials, record explicit tracker, attribution,
ID retention, cache/expiry, image and release approval requirements, then obtain
any required permission before enabling a bounded local smoke test.

Phase 3.4 authentication uses Supabase solely for user identity. Its availability
and profile bootstrap do not depend on metadata providers. The MAL decision
remains PENDING and its live configuration remains disabled.

Sources attempted (official, inaccessible during review):

- https://myanimelist.net/apiconfig/references/api/v2
- https://myanimelist.net/apiconfig/agreement

Secondary technical reference (not evidence of licensing permission):

- https://github.com/nstratos/go-myanimelist/blob/main/mal/doc.go
- https://github.com/patmendoza330/animelistextract

## Bounded live evidence

One direct batch request returned HTTP 200 and explicit instance-of statements.
Then the actual Python adapter successfully searched three public example titles
and retrieved these four distinct details on the review date:

| Query/title | Media kind | Source identity | Direct classification evidence | Reported episodes | Final total |
|---|---|---|---|---|---|
| Detective School Q | anime | Q124570859 | Q63952888 | 45 | unknown |
| Detective School Q | manga | Q143830 | Q21198342 | not applicable | unknown |
| Solo Leveling | manhwa | Q106588507 | Q74262765 | not applicable | unknown |
| Star Martial God Technique | manhua | Q141674520 | Q137637896 | not applicable | unknown |

Search also returned Detective School Q Premium manga (Q124574105), and
Solo Leveling anime (Q112898063) and Beyond the System anime (Q140423750).
The Solo Leveling results had a continuation offset of 10. The other two
queries had no continuation. This small probe establishes supported examples,
NOT recall, completeness, accuracy across the catalogue, or a service SLA.
The detail lookups used the same provider's cache populated by the live entity
batch calls. No full raw responses or imagery are retained in Git.
Actual upstream 429/maxlag was not intentionally triggered; throttling,
Retry-After, invalid responses and network outages are tested through mocks.

Reproduce once with explicit local live opt-in and
`uv run python scripts/probe_metadata.py` from backend; ordinary CI uses mocks
only. Source data can change, so compare identities/fields with current data,
not a hardcoded historical result. No private notes, account information or
library history should ever be sent to a provider.

## Technical scope and classification policy

- Search uses supported English entity search; retrieve candidate entities
  in a bounded batch. Identity is (provider, media kind, source ID), never a
  title string. A match is a candidate, not a verified/added internal title.
- Only reviewed direct non-deprecated instance-of (P31) classes are eligible:
  Q63952888/Q11086742 (TV anime), Q20650540 (anime film), Q113671041 (ONA),
  Q21198342 (manga series), Q74262765/Q562214 (manhwa series/manhwa),
  Q137637896/Q754669 (manhua series/manhua). No title or origin inference;
  records with conflicting recognized classes or formats are rejected. A direct
  class does not establish universal correctness; manual review remains needed.
  Broader, unclassified or ambiguous results may be omitted, including seasons,
  specials, novels or records with unusual classifications.
- Return label/aliases, short structured description, explicit supported
  single origin and format, unambiguous year, optional reported episode count,
  source URL, revision (if supplied), retrieval time and CC0 provenance.
  No final counts/status are inferred from a reported count; chapter, volume,
  release date, rating and cover availability remain unknown. No external ID
  merging, scraping, image hotlinking, schedules, recommendations or ingestion.
- Bounded search query 2–120 characters, limit 1–10, offset 0–40; filtering
  follows search and may result in an empty intermediate page. Preserve a
  valid continuation within the bound. Search is intentionally partial.
- Fixed HTTPS API endpoint, descriptive User-Agent, maxlag=5, serialized
  requests paced at least one second apart in each process, total request
  timeout 12 seconds, no redirects or automatic retry, decoded response limit
  2 MB. Cooldown with jitter/backoff and Retry-After on failures. Use a single
  local worker; process-local pacing/caches are not a distributed rate limiter.
  Do not intentionally trigger upstream throttling or batch scrape.
- Normalized in-memory cache 5-minute TTL, at most 128 entries each for search
  and detail; hashed search keys; no raw response or DB cache, no persistence.
  Run dev server bound to loopback with access logging disabled for live search
  to avoid retaining query text in access logs.
- Unsupported operations return explicit 501, disabled search/detail return
  503, missing matches 404, throttling 429 and retry header. No fake empty list
  for unsupported data. Readiness continues to depend on core DB/schema only.

## Fallback and next gate

Continue fixtures/disabled-provider development; future private manual title
creation requires verified auth, explicit media type, user-owned internal
identity, optional unknown totals/precision and independent chapter/episode/
volume labels. Never silently merge on name or change user progress after a
provider correction. Offline/manual tracking, ingestion, user-facing catalogue,
provider selection UI and release calendar remain future implementations.

The local dev proof routes are not the public catalogue contract. Public
/v1/capabilities remains false for catalogue/tracking/auth. Disable live
provider by switching METADATA_PROVIDER=none and METADATA_LIVE_ENABLED=false.
Preview/production remains blocked until Phase 3.4 has real verified Supabase
auth, tenant isolation and deployment safety proof; hosting the provider also
requires a separate permission, capacity and privacy review.

## Phase 3.6 confirmation

MAL remains PENDING and live access is disabled, including startup rejection of live opt-in. No live MAL requests occurred. Wikidata local-only authorized capabilities and previous live evidence remain unchanged; this phase reran provider regression tests. Fixture provider requires explicit local/test mode and uses synthetic data. Manual entry is future connected functionality, and no approved automatic production discovery provider exists. The default disabled provider did not prevent health/readiness or actual Auth integration.

## Phase 5 provider decision

Manual title entry and owner-visible local catalogue search are active. The controlled local Wikidata proof and earlier decision register remain valid. The live core API does not import provider metadata or artwork, and automatic discovery is disabled. MAL remains pending. Provider candidate additions return a typed disabled error. Canonical title UUIDs and existing external identity constraints protect identity; similarly named manual titles remain distinct.

## Phase 5.2.1 — Kitsu permission review (22 December 2026)

Kitsu is the preferred automatic metadata candidate. The official JSON:API reference
and public documentation repository were available. The reference describes public
read operations for anime, manga and episodes, JSON:API filtering, bounded offset
pagination and related-resource inclusion. Adult-restricted resources require
authorization and are excluded from our public metadata scope. The official manga
subtype enum explicitly lists manga, manhwa and manhua. The API uses a shared manga
resource namespace for these reading types.

The official terms at https://kitsu.app/terms were unavailable to the research
tool and displayed a security verification page in the browser. The terms link
from the documentation (https://kitsu.io/terms) returned only a JavaScript shell.
The Apache 2.0 label on the technical documentation does not establish permission
to reuse catalogue text, images or data. No live catalogue requests were made.

| Intended use | Evidence | Decision |
|---|---|---|
| Independent tracker and public metadata display | Public technical read operations exist. Use permissions in the service terms remain unavailable. | PENDING |
| Cache normalized or raw data | No verified retention or cache grant. | PENDING, zero Kitsu cache |
| Persist external IDs, metadata and normalized fields | Documented resource IDs and fields support a technical mapping. Storage and redistribution permission unverified. | PENDING, zero database import |
| Display poster and banner artwork | Documented image references. Reuse rights unverified. | PENDING, placeholders only |
| Attribution and normalization | Technical schema supports source identity. Legal requirements unverified. | PENDING, synthetic attribution only |

**Decision: PENDING.** KITSU_API_ENABLED=false, fixed HTTPS base URL and mock-only
transport. Candidate endpoints are authenticated and fail with PROVIDER_DISABLED
in the ordinary running release. The capability response explicitly disables
Kitsu, automatic discovery and candidate imports. The adapter maps only documented
subtypes and retains unknown reading media as unclassified. It keeps source identity
as provider plus anime/manga resource namespace plus source ID, independent of
the classified reading subtype. No Kitsu account, token, secret or artwork request
is used.

After permissions are documented, confirm the actual kitsu.app legacy API behavior,
including anime, manga, manhwa and manhua coverage, rate limits, relationship
pagination, cache/retention, artwork and attribution. The intended selection order
is Kitsu, approved local Wikidata capabilities, then manual entry. Mocked Kitsu to
Wikidata fallback was verified. MyAnimeList remains disabled. No other provider
integration was introduced.

Official sources:

- https://hummingbird-me.github.io/api-docs/
- https://github.com/hummingbird-me/api-docs
- https://github.com/hummingbird-me/api-docs/blob/openapi3/api/schemas/enums/subtype_manga.yml
- https://github.com/hummingbird-me/api-docs/blob/openapi3/api/schemas/resources/media.yml
- https://github.com/hummingbird-me/api-docs/blob/openapi3/api/schemas/resources/episode.yml
- https://github.com/hummingbird-me/kitsu-server/blob/the-future/app/models/manga.rb
- https://github.com/hummingbird-me/kitsu-server/blob/the-future/app/resources/media_resource.rb
- https://github.com/hummingbird-me/kitsu-server/blob/the-future/app/resources/episode_resource.rb
- https://github.com/hummingbird-me/kitsu-server/blob/the-future/app/resources/media_relationship_resource.rb
- https://kitsu.app/terms (security verification prevented reading)
- https://kitsu.io/terms (JavaScript shell only)

### Phase 5 acceptance audit

Kitsu remains PENDING and disabled. Its adapter, synthetic tests and candidate gates were retained. Live discovery and metadata/artwork import remain gated. The manual catalogue, library and progress acceptance suite is independent of provider approval. See the [completion report](../phase5-completion-report.md).

## Phase 6B provider gate

The manual calendar, private franchise links and metadata availability reporting are implemented independently of provider permission. Live Kitsu/MAL access, external release schedules, verified provider relationship ingestion, artwork and metadata refresh remain disabled. Explicit refresh requests return a typed manual/provider-disabled status with existing provenance, missing fields and mismatch indication; they leave all personal records and metadata untouched. No new providers were introduced.
