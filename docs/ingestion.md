# Phase 3 ingestion

Run this separately from FastAPI; browsing never starts ingestion. From `backend/`,
after `uv sync --locked`, migrations and the outlet seed:

```sh
uv run python -m app.ingest
uv run python -m app.ingest --outlet lse
uv run python -m app.ingest --outlet lse --outlet globalvoices
```

On Annika's current checkout, `.venv/bin/python -m app.ingest` works without a global
uv installation. Run manually no more often than every 15 minutes during development,
except for a controlled verification rerun. Scheduling and overlap prevention are
Phase 6 work. No queue or background API task is needed.

The command emits JSON with one summary per source: outlet slug, run UUID, status,
fetched/inserted/duplicate/rejected counts and safe error code. Exit status is 0 when
all selected sources succeed (including an empty feed), 1 for any failed/partial run
or unavailable database, and 2 for invalid command arguments or unknown/inactive slugs.
No active sources returns `{"runs": []}` and exit 0; seed/configure sources first.

## Source boundaries and request limits

Only active database outlets can be selected. Their feed address and terms URL must
also match the checked-in policy in `app/feeds.py`. The initial two policies are LSE
British Politics and Policy and Global Voices UK. Merely editing a database URL or
activating an unreviewed outlet cannot enable arbitrary fetching. There is no URL
argument, no article-page fetch, and no redirect following. Adding a source requires
an explicit policy review, a code policy entry and compatible metadata in the seed.

Per source: at most three attempts, a five-second connect timeout and ten-second
network-inactivity timeout; a streaming response budget of 20 seconds checked as
chunks arrive. A read can still wait up to its inactivity timeout between checks.
Decoded response bodies are capped at 2 MB. Process at most 100 entries; excess
entries are counted as rejected so truncation cannot masquerade as complete ingestion.
Sources run sequentially; the default run has at most six feed requests.

Transport errors and HTTP 408/500/502/503/504 receive bounded 0.5s/1s retry delays.
Other statuses are terminal. HTTP 429 and error responses with `Retry-After` defer
to a later manual run without immediate retries. TLS verification stays enabled.
Environment proxies are not automatically adopted. XML DTDs, entities and external
references are rejected. HTTP responses and whole-feed parsing failures are recorded
as source failures; one source's failure does not stop later sources.

## Normalisation and reuse

Supports RSS 2.0 and Atom, including supplied author metadata. Stores headline,
original/canonical URL, source feed/GUID, author names, publication/ingestion timestamps
and a plain-text supplied description of at most 500 characters. HTML script/style
content and control characters are removed. Long descriptions have an explicit
`description_truncated` flag; headlines longer than 500 characters are rejected.
Full-text/content elements, images and embedded media are not stored or fetched.

Missing/invalid dates or missing timezones produce a null publication timestamp with
a warning; publication time is never replaced with ingestion time. Future timestamps
are preserved with a warning. Atom `updated` is not treated as a publication date.
Missing headline, author attribution, unusable link or conflicting rights rejects the
individual item without stopping valid entries.

Stored provenance includes normalisation version, RSS/Atom format, source run UUID,
text basis, licence and publisher-policy URLs, truncation and date warnings.
`content_attribution` retains the feed-supplied author, publisher, headline, original
article URL and licence URL. Author names are as supplied by the feed; they have not
been independently checked against article pages. Frontend display must retain these
credits and identify shortened descriptions as excerpts.

Publisher policies are the default licence basis. Explicit RSS/Atom rights declarations
must match the reviewed source licence; unknown declarations or `All rights reserved`
are rejected. Global Voices' exact plain-text notice is an explicitly supported alias
for its reviewed attribution policy. It is not accepted for other sources. The worker
cannot discover rights exceptions only present on an article page; preserve this
limitation and review exceptions reported by publishers before further use. It does
not claim item-by-item legal certification or modify the source licence.

See [source research](source-research.md) for primary policy links and corpus limits.
Outlet political ratings and article framing analysis remain separate later phases.

## Duplicates and run persistence

Canonicalisation lowercases scheme/host, removes default ports and fragments, and
removes `utm_*`, `fbclid`, `gclid`, `mc_cid` and `mc_eid`. Functional query parameters
and their ordering are retained (encoding is normalised). URL paths retain case and
trailing slashes. Article links must use the reviewed publisher host and supported
path; no arbitrary linked URL is fetched. HTTP and HTTPS are kept distinct.

PostgreSQL's unique article URL and `ON CONFLICT DO NOTHING` prevent duplicate inserts,
including overlapping runs. Duplicate counters include duplicates within a feed.
Existing records retain their original content, provenance and first-ingestion date;
this baseline does not update articles when publishers revise them. GUIDs are
provenance, not globally unique IDs. Different URLs for the same reporting can still
produce separate articles; later story grouping does not alter this URL rule.

An `IngestionRun` is committed before network access, so an interrupted process leaves
a visible `running` attempt. Article inserts and the terminal summary commit together.
Per-entry database constraint errors use savepoints and count as rejected; a larger
storage failure rolls back the article transaction and records a failed run where
the database remains available. If even the run cannot be saved, the CLI reports
`run_persistence_failed` with a null run ID; no successful persistence is implied.

Run status is `succeeded` with no rejected entries, `partial` with some valid entries
and some rejected, and `failed` when all entries are rejected or the feed cannot be
processed. Empty valid feeds succeed with zero counts. `fetched_count` is the entry
count of a successfully parsed/rights-validated feed; whole-feed failures report zero.
Partial runs include duplicate accepted entries when calculating their status.

Database connection failure yields a safe nonzero CLI result. If the process is killed,
running records require manual inspection; automatic recovery and run locking are
deferred. Do not run multiple manual workers deliberately. No ingestion run clears
history or claims the source contains all reporting.

## Inspect results

From the repository root (use Docker's bundled Compose executable if needed):

```sh
docker compose exec -T db psql -U news -d news_bias -c 'SELECT status, started_at, finished_at, fetched_count, inserted_count, duplicate_count, rejected_count, error_code FROM ingestion_runs ORDER BY started_at DESC LIMIT 10'
docker compose exec -T db psql -U news -d news_bias -c 'SELECT o.slug, count(a.id), max(a.published_at) FROM outlets o LEFT JOIN articles a ON a.outlet_id=o.id WHERE o.is_active GROUP BY o.slug ORDER BY o.slug'
```

Freshness comes from attempts and terminal statuses, not the outlet verification
timestamp. A recent successful fetch may contain only old reporting: publication
recency is a separate fact. No new domain HTTP endpoints are implemented in Phase 3;
the frontend should continue to use the API contract mocks until Phase 4/5.

## Deterministic tests

RSS/Atom fixtures in `backend/tests/fixtures/` are synthetic. `httpx.MockTransport`
simulates failures, timeouts, retry statuses, redirects and large responses. Tests
never depend on publisher availability. Database tests require an empty disposable
PostgreSQL database; never run them against the development dataset.

From the repository root:

```sh
docker compose exec -T db createdb -U news news_bias_phase3_check
cd backend
DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase3_check uv run alembic upgrade head
TEST_DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase3_check uv run pytest -q
uv run ruff check .
uv run ruff format --check .
cd ..
docker compose exec -T db dropdb -U news news_bias_phase3_check
```

Without `TEST_DATABASE_URL`, database cases are explicitly skipped; pure parsing,
HTTP/CLI and API smoke tests still run. All live checks must be separate and intentional.
