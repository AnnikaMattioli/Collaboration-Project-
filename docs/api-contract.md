# Initial API contract — draft v0.1

For James's mock frontend integration. Only `/health` is implemented in Phase 1.
All other endpoints below are **planned**; they currently return HTTP 404, including
IDs that appear in these examples. Examples are synthetic fixtures, not live news,
verified outlets or political ratings. Agree changes together before implementation.

Phase 2 adds persistence and metadata seeds; Phase 3 adds manual ingestion. Endpoint status is
unchanged. Ten outlet metadata records are seeded; only LSE and Global Voices UK are
eligible for the metadata-only prototype, with eight candidates inactive. See
[data model](data-model.md) and [source research](source-research.md).

Base URL: `http://127.0.0.1:8000`. No prefix or authentication in this local prototype.
JSON response bodies; UTC RFC 3339 timestamps with `Z` or `+00:00`. Unknown timestamps
are `null`, never fabricated. IDs are opaque UUID strings. Clients must not derive
meaning from them. An unknown resource returns 404; an existing resource with no
analysis returns 200 with an explicit unavailable status.

## Shared planned conventions

Lists use `page` (default 1, minimum 1) and `page_size` (default 20, range 1–100).
Responses contain `items`, `page`, `page_size`, `total` (matching record count).
Pages beyond the last return empty `items`. Offset pagination can shift while new
data is ingested; refresh from page 1. Empty collections return 200, never 404.

Freshness objects use `last_attempt_at`, `last_success_at`, `last_status`
(`never_run`, `running`, `succeeded`, `partial`, `failed`) and `is_stale` (boolean
or null). Before any successful ingestion, `is_stale` is null. Draft stale threshold:
last success more than 60 minutes ago. Include `stale_after_seconds: 3600` so clients
can explain the threshold. Freshness does not claim a feed contains all reporting.
Global freshness alone cannot establish individual outlet health; coverage includes
per-outlet freshness. Failure messages exposed to users omit credentials and internals.

Errors use a shared envelope (all routes, except the documented `/health` 503):

```json
{"error":{"code":"http_404","message":"Not Found","details":[],"request_id":"f049a008-a7ae-47fd-8656-f1f4c35f3828"}}
```

`X-Request-ID` is present on application responses and matches error bodies.
404 = unknown resource, 422 = invalid query/path input (`validation_error`),
500 = unexpected failure (`internal_error`, safe generic message).
422 details contain `location` (array), `message`, and `type`, without echoed inputs.
Planned routes will reject unsupported query parameters with 422, rather than silently
ignoring misspelled filters. This validation is not implemented yet.

## GET /health — implemented

No query parameters. 200 when the database is reachable:

```json
{"status":"ok","database":"ok","checked_at":"2026-12-10T16:00:00Z"}
```

503 when the API is running but the database is unavailable:

```json
{"status":"degraded","database":"unavailable","checked_at":"2026-12-10T16:00:00Z"}
```

Health checks do not assert ingestion freshness or schema revision readiness.

## GET /stories — planned, Phase 4

Filters (AND across filters): `topic` (one exact topic slug), `outlet_id` (one UUID),
`leaning` (one of `left`, `centre_left`, `centre`, `centre_right`, `right`, `unrated`),
`published_from` and `published_to` (timezone-aware RFC 3339, inclusive lower and
exclusive upper bounds). Invalid date ranges return 422. A story matches dates using
`latest_published_at`, the maximum known member publication timestamp; stories with
no known publication timestamps are excluded when date filters are used.
Outlet/leaning filters match member articles; when combined, the same article's
outlet must satisfy both. Unknown valid topic/outlet IDs return an empty collection.
Only explicitly mapped, sourced ratings can participate in leaning filters;
unmapped or missing ratings are `unrated`. These labels describe outlets, not articles.
Rating support is completed in Phase 5; unsupported leaning filters must not silently
pretend to work during Phase 4.

Fixed ordering: `latest_published_at DESC NULLS LAST, id ASC`. No custom sort yet.

```json
{
  "items": [{
    "id": "10000000-0000-4000-8000-000000000001",
    "title": "Example local transport announcement",
    "topic": "transport",
    "first_published_at": "2026-12-10T10:00:00Z",
    "latest_published_at": "2026-12-10T11:00:00Z",
    "updated_at": "2026-12-10T11:10:00Z",
    "article_count": 2,
    "outlet_count": 2
  }],
  "page": 1, "page_size": 20, "total": 1,
  "freshness": {
    "last_attempt_at": "2026-12-10T11:05:00Z",
    "last_success_at": "2026-12-10T11:05:00Z",
    "last_status": "succeeded", "is_stale": false, "stale_after_seconds": 3600
  }
}
```

Story titles are representative headlines, not generated claims of neutrality.
`updated_at` records stored story changes, separately from publication time.

## GET /stories/{id} — planned, Phase 4

UUID path, 404 if unknown. Returns `story` (same fields as a list item), `articles`
(paginated list envelope) and `freshness`. `page`/`page_size` apply to articles.
Article order: `published_at DESC NULLS LAST, id ASC`. Article fixture shape:

```json
{
  "id": "20000000-0000-4000-8000-000000000001",
  "outlet_id": "30000000-0000-4000-8000-000000000001",
  "headline": "Example headline for frontend mock data",
  "description": null,
  "url": "https://example.com/mock-article",
  "published_at": "2026-12-10T10:00:00Z",
  "ingested_at": "2026-12-10T10:05:00Z"
}
```

## GET /stories/{id}/coverage — planned, Phase 4

UUID path, 404 if unknown. No list filters. Returns every actively tracked outlet,
ordered by `outlet_id ASC`; article IDs within a row are sorted ascending.
`matched` means at least one stored article assigned to this story.

```json
{
  "story_id": "10000000-0000-4000-8000-000000000001",
  "outlets": [{
    "outlet_id": "30000000-0000-4000-8000-000000000001",
    "outlet_name": "Synthetic Example Outlet",
    "status": "no_match",
    "message": "No matching article found in our dataset",
    "article_count": 0,
    "article_ids": [],
    "freshness": {
      "last_attempt_at": null, "last_success_at": null,
      "last_status": "never_run", "is_stale": null, "stale_after_seconds": 3600
    }
  }]
}
```

For a matched row, `status` is `matched`, `message` is null and article IDs/count
contain the matches. Missing matches may reflect access limits, failed ingestion,
or grouping errors; never label them as proof that an outlet did not cover a story.

## GET /outlets — planned, Phase 5

Uses shared pagination. Optional `leaning` filter uses the same vocabulary and
semantics as `/stories`. Ordering: `name ASC, id ASC` using database collation.

```json
{
  "items": [{
    "id": "30000000-0000-4000-8000-000000000001",
    "name": "Synthetic Example Outlet", "website_url": "https://example.com",
    "country": "GB", "is_active": true,
    "rating_status": "unrated", "normalised_leaning": null, "ratings": []
  }],
  "page": 1, "page_size": 20, "total": 1
}
```

Each future `ratings` entry retains `source_name`, `source_url`, `original_label`,
`methodology_url`, `retrieved_at`, nullable `reviewed_at`, `attribution`, `reuse_notes`,
nullable `normalised_label`, and nullable `mapping_methodology_url`.
No invented rating fixture is provided. Multiple differing ratings remain visible;
do not average them. Draft rule: no mapped ratings or conflicting mapped labels
produce `normalised_leaning: null`; expose `rating_status` as `unrated` or `disputed`
respectively. A disputed outlet does not match a single leaning or `unrated` filter.
Mapping/reuse research is deferred to Phase 5 and may require contract revision.

## GET /articles/{id}/analysis — planned, Phase 5

UUID path, 404 if the article is unknown. No query parameters. Existing article
without supported analysis returns 200:

```json
{
  "article_id": "20000000-0000-4000-8000-000000000001",
  "status": "unavailable", "reason": "not_processed",
  "method": null, "version": null, "analysed_at": null,
  "text_basis": [], "signals": [],
  "notice": "Heuristic framing signals are indicators to inspect, not an objective bias score."
}
```

`status`: `available`, `partial`, `unavailable`. Unavailable reasons:
`not_processed`, `insufficient_text`, `processing_failed`. Available analysis has
`reason: null`; partial analysis uses `insufficient_text`. `text_basis` lists the
actual fields used: `headline`, `description`, `full_text` (only where permitted).
`method`, `version` and `analysed_at` are required for available/partial analysis.
An available result with no signals uses `signals: []`; it does not imply neutrality.

Synthetic available signal shape:

```json
{
  "kind": "potentially_loaded_language",
  "explanation": "This term can carry an evaluative tone; context may justify its use.",
  "evidence": [{
    "article_id": "20000000-0000-4000-8000-000000000001",
    "field": "headline", "text": "Example shocking announcement",
    "start": 8, "end": 16, "matched_text": "shocking"
  }]
}
```

Offsets are zero-based Unicode code-point indexes with exclusive `end`, into the
exact stored field; `text` is a context excerpt. Cross-article comparisons include
evidence for each article. Frontends using JavaScript must account for code points
versus UTF-16 indexes. Signal support depends on available text; no sentiment-derived
political bias or unsupported overall bias score is returned.

## Local frontend integration

Use this document for mocks until routes are implemented. Point actual requests at
`http://127.0.0.1:8000`; browser origin defaults to `http://localhost:3000`.
Configure other origins in `backend/.env`. Display unavailable, empty, failure,
stale and never-ingested states separately. Keep outlet ratings visually separate
from article framing signals. No user-submitted URL fetching is part of this API.
