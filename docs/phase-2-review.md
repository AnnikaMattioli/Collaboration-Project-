# Phase 2 review — 19 December 2026

Phase 1 is open in [pull request #1](https://github.com/AnnikaMattioli/Collaboration-Project-/pull/1).
Phase 2 changes are local on `backend/phase-2-data-model`, based on the Phase 1 branch.
This branch is prepared for commit and push for review; Phase 1 remains a separate PR.

## Implemented

- Seven SQLAlchemy models and a reviewed reversible Alembic migration.
- Unique article URLs, foreign keys, one active story assignment per article,
  required matching/version metadata, rating-source requirements and explicit mapping,
  full-text permission evidence fields, analysis availability and ingestion counters.
- Idempotent offline metadata seed for ten sources, preserving
  stable IDs and operator activation/clearance settings. No ratings or news are seeded.
- Research on ten candidates covering UK news or analysis, a source-access result artifact, data model
  documentation and documented commands to run the integration tests.

See [data-model.md](data-model.md), [source-research.md](source-research.md) and
[backend setup](../backend/README.md) for decisions, evidence and commands.

## Validation

- 18 tests passed: five API smoke tests and 13 live PostgreSQL integration cases.
- Clean full migration, rollback to Phase 1, rollback to base, reapply and repeated
  upgrade passed on a disposable database. Alembic reported no schema drift.
- Ruff lint and format checks passed, as did Git whitespace checks.
- Expanded-seed idempotence tests passed, including preservation of operator clearance
  and deactivation decisions. Development seed verification found ten outlets, exactly
  two active, zero articles and zero ratings.
- All ten bounded feed checks returned HTTP 200 and parseable XML, with actual
  response timestamps/counts recorded. Routine tests do not depend on live feeds.
- One existing upstream Starlette/httpx TestClient deprecation warning remains.

The disposable database was removed after verification. The development database
is migrated to `ad211b915049` and contains ten metadata records.

## Source selection and limits

Annika approved including academic analysis and wider UK coverage. LSE British Politics
and Policy and Global Voices' UK feed are initially active for attributed metadata and
separate analysis, subject to the publisher policies and item-specific exceptions
recorded in the seed. The other eight remain disabled pending suitable permission.
No ingestion command or full-text storage is enabled by this phase.

Global Voices is Netherlands-based; its UK-specific feed is selected, but the newest
item at verification was September 2026. LSE publishes academic commentary. These are
useful starting points, not a representative or politically balanced news sample.
Coverage comparisons must expose these limits. No publisher has been contacted,
no paid service has been added, and no ratings have been inferred.

The JSON evidence payload is stored but signal-specific span validation is Phase 5.
URL normalisation and duplicate handling beyond exact stored URLs are Phase 3.
Story aggregation, grouping logic and domain endpoints remain later phases.

Phase 2 is ready for review. Stop and obtain Annika's explicit approval before Phase 3.
