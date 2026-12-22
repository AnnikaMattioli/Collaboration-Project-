# Phase 3 review — 22 December 2026

Review branch: `backend/phase-3-ingestion`, based on the Phase 2 branch.

## Built

- Separate manual ingestion command for the two reviewed, active sources.
- Bounded HTTP requests/retries, safe RSS/Atom parsing and normalised article metadata.
- Attribution/licence provenance, capped descriptions and publication-date uncertainty.
- Exact canonical-URL duplicate prevention, isolated source failures and persistent run summaries.
- Synthetic feed fixtures, deterministic HTTP tests and PostgreSQL integration tests.

Existing Phase 2 tables support this work; no new migration or API route is needed.
Run and inspection commands are in [ingestion.md](ingestion.md).

## Checks and observed live behaviour

- 52 tests passed with the disposable PostgreSQL database enabled, including 20 database
  integration cases. No automated test used live publisher services.
- Ruff lint and formatting and Git whitespace checks passed.
- Live first pass: Global Voices was held for a plain-text feed rights declaration;
  LSE still succeeded and stored 10 articles. The failed run remains recorded.
- Confirmed the declaration against the published Global Voices policy; added its exact
  notice as a source-specific supported form and regression-tested rejection of unknown
  notices and use of that alias by other sources.
- Second live pass: Global Voices fetched/stored 15; LSE fetched 10 and counted all 10
  as duplicates with zero new inserts. Both terminal statuses were `succeeded`.
- Development database: 25 articles total, no stored full text and no records missing
  attribution/licence evidence. Global Voices' latest publication was 29 September 2026;
  LSE's was 21 December 2026. Successful fetch time does not imply recent reporting.
- One existing upstream Starlette/httpx TestClient deprecation warning remains.

The disposable test database was removed after verification. Live records remain
locally for the next phase; no publisher article content was committed to Git.

## Limitations and next step

Only two sources are enabled; the other eight candidates remain disabled pending
reuse clearance. These sources do not represent the whole UK news landscape.
Rights exceptions not exposed in the feed need separate review. Author attribution
is feed-supplied; the worker does not fetch article pages. Existing article content
is not refreshed on duplicates, and URL variants may still refer to the same article.
Feeds with invalid XML fail as a whole; malformed individual entries are rejected.

Scheduling, run overlap prevention and interrupted-run recovery remain Phase 6 work.
Story grouping, coverage API and framing analysis have not started. Stop for Annika's
explicit review and approval before Phase 4.
