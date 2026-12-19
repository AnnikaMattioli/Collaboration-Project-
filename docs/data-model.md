# Phase 2 data model

All entity IDs are UUIDs. All persisted timestamps use PostgreSQL `timestamptz`;
application/API timestamps are UTC. Missing publication dates remain null. Foreign
keys restrict deleting referenced rows, avoiding silent loss of supporting evidence.
SQLAlchemy's Python defaults generate IDs, empty JSON values and initial statuses;
raw SQL inserts must explicitly provide those required values. Creation timestamps
also have server defaults.

| Table | Stored information and important rules |
|---|---|
| `outlets` | Stable unique slug, name, website, publisher country, one prototype feed, source/terms links, verification date, attribution, reuse notes, clearance status and activation. Activation requires a feed, terms link, verification timestamp and `permitted_metadata` clearance. A record does not itself prove rights. |
| `outlet_ratings` | Original source label, source URL/name, methodology, retrieval/review times, attribution and reuse notes. Optional mapped label requires an explicit mapping URL. Multiple sources and dated snapshots coexist. No records are seeded. |
| `articles` | Unique canonical URL, original URL, feed source, GUID, headline, description, authors, publication/ingestion times and JSON provenance. Full text requires a permission URL and attribution; both are necessary evidence fields, not automatic legal clearance. |
| `stories` | Representative title, optional topic, member publication bounds, creation/update times. Bounds/counts are to be maintained transactionally by the Phase 4 grouping service. |
| `story_articles` | Article/story association, score in [0,1], method, algorithm version, assignment/end timestamps. A PostgreSQL partial unique index allows **at most one active assignment per article**, including concurrent inserts. End the old assignment and flush before inserting its replacement; retain old records for inspection. |
| `article_analyses` | Article, availability/reason, method/version, input fingerprint, text basis, timestamp, signals with evidence. Unique article/method/version/input prevents duplicate runs. A changed input or algorithm can produce another record. No outlet-rating input field or overall bias score exists. |
| `ingestion_runs` | Per-outlet source URL, start/end, status, fetched/inserted/duplicate/rejected counts, safe error code/message. Terminal runs require a finish time; counters are nonnegative and cannot exceed fetched count. Unfinished runs remain visible as `running`; recovery is Phase 3/6 work. |

JSON evidence is an array, with field-level validation to be implemented alongside
the Phase 5 signal producer. The database validates availability, supported text basis
and empty signals for unavailable analyses, but does not validate every evidence span.
`input_fingerprint` is a 64-character input identity field; it is not a political score.
If no analysis row exists the later API synthesises the contract's `not_processed`
unavailable response; stored failed attempts retain method/version/run time.

Published/ingested timestamps differ. Ingestion runs are the source of freshness;
outlet `verified_at` is the date the feed was checked, **not** its last ingestion time.
Per-outlet run indexes support freshness queries. Article publication/outlet indexes
support filtering; story date/ID ordering matches the draft API. Membership and analysis
indexes support joins. These choices are initial; query-plan evaluation is Phase 6.

URL uniqueness compares stored canonical strings. URL normalisation, tracking-parameter
handling and article deduplication beyond exact URLs belong to Phase 3. The model does
not assume GUIDs are globally unique. Prototype feeds are one per outlet; expand to a
separate feed entity only if multiple feeds require distinct configuration or freshness.

`Story.updated_at` updates through SQLAlchemy writes; raw SQL grouping updates must
set it explicitly. UTC-aware datetimes are required at ingestion boundaries in the
future worker. PostgreSQL will accept naive timestamps according to the connection
timezone, so the schema alone cannot validate external timezone input.

The API contract remains a draft: no domain routes are implemented by this phase.
