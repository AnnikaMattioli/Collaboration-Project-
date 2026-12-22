"""Manual metadata ingestion: python -m app.ingest [--outlet lse]."""

import argparse
import json
import logging
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.db import get_engine
from app.feeds import POLICIES, FeedError, fetch_feed, parse_feed
from app.models import Article, IngestionRun, Outlet

logger = logging.getLogger("news_ingestion")


@dataclass(frozen=True)
class Source:
    id: UUID
    slug: str
    name: str
    feed_url: str
    terms_url: str
    access_status: str


def result(source: Source, run: IngestionRun) -> dict:
    return {
        "outlet": source.slug,
        "run_id": str(run.id),
        "status": run.status,
        "fetched": run.fetched_count,
        "inserted": run.inserted_count,
        "duplicates": run.duplicate_count,
        "rejected": run.rejected_count,
        "error_code": run.error_code,
    }


def ingest_source(source: Source, sessions, client: httpx.Client, sleep=time.sleep) -> dict:
    # Persist the attempt before any network operation; interrupted runs stay visible.
    with sessions() as session, session.begin():
        run = IngestionRun(
            outlet_id=source.id, source_url=source.feed_url, started_at=datetime.now(UTC)
        )
        session.add(run)
        session.flush()
        run_id = run.id

    try:
        policy = POLICIES.get(source.slug)
        if not policy or source.feed_url != policy.url or source.terms_url != policy.terms_url:
            raise FeedError(
                "unreviewed_source", "Source configuration does not match a reviewed policy"
            )
        if source.access_status != "permitted_metadata":
            raise FeedError("source_not_permitted", "Source has no metadata reuse clearance")
        parsed = parse_feed(fetch_feed(policy, client, sleep), policy)
        rejections = Counter(parsed.rejections)
        with sessions() as session, session.begin():
            run = session.get(IngestionRun, run_id)
            run.fetched_count = parsed.fetched_count
            for values in parsed.articles:
                values = {
                    **values,
                    "outlet_id": source.id,
                    "provenance": {**values["provenance"], "ingestion_run_id": str(run_id)},
                }
                values["content_attribution"] = f"{source.name}; {values['content_attribution']}"
                try:
                    with session.begin_nested():
                        stored_id = session.scalar(
                            insert(Article)
                            .values(**values)
                            .on_conflict_do_nothing(index_elements=[Article.url])
                            .returning(Article.id)
                        )
                except IntegrityError:
                    rejections["storage_constraint"] += 1
                    continue
                if stored_id is None:
                    run.duplicate_count += 1
                else:
                    run.inserted_count += 1
            run.rejected_count = sum(rejections.values())
            if not run.rejected_count:
                run.status = "succeeded"
            elif run.inserted_count + run.duplicate_count:
                run.status = "partial"
            else:
                run.status = "failed"
            if rejections:
                run.error_code = "entries_rejected"
                run.error_message = "; ".join(
                    f"{key}={count}" for key, count in sorted(rejections.items())
                )
            run.finished_at = datetime.now(UTC)
            summary = result(source, run)
        return summary
    except Exception as exc:  # noqa: BLE001 -- isolate each source, never expose raw exceptions
        if isinstance(exc, FeedError):
            code, message = exc.code, exc.message
        elif isinstance(exc, SQLAlchemyError):
            code, message = "persistence_failed", "Article transaction rolled back"
        else:
            code, message = "unexpected_failure", "Source processing failed"
        logger.warning("Source failed outlet=%s run_id=%s code=%s", source.slug, run_id, code)
        with sessions() as session, session.begin():
            run = session.get(IngestionRun, run_id)
            run.status = "failed"
            run.finished_at = datetime.now(UTC)
            run.error_code = code
            run.error_message = message
            return result(source, run)


def ingest_sources(
    sessions, client: httpx.Client, slugs: list[str] | None = None, sleep=time.sleep
) -> list[dict]:
    with sessions() as session:
        outlets = session.scalars(select(Outlet).order_by(Outlet.slug)).all()
        if slugs:
            selected = set(slugs)
            active = {outlet.slug for outlet in outlets if outlet.is_active}
            if selected - active:
                raise ValueError("Selected outlet is unknown or inactive; use a seeded active slug")
        else:
            selected = {outlet.slug for outlet in outlets if outlet.is_active}
        sources = [
            Source(
                outlet.id,
                outlet.slug,
                outlet.name,
                outlet.feed_url,
                outlet.terms_url,
                outlet.access_status,
            )
            for outlet in outlets
            if outlet.slug in selected
        ]
    summaries = []
    for source in sources:
        try:
            summaries.append(ingest_source(source, sessions, client, sleep))
        except Exception:  # noqa: BLE001 -- even run-persistence failure must not stop other feeds
            logger.error("Could not persist ingestion run outlet=%s", source.slug)
            summaries.append(
                {
                    "outlet": source.slug,
                    "run_id": None,
                    "status": "failed",
                    "error_code": "run_persistence_failed",
                }
            )
    return summaries


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch reviewed active feeds; no article pages")
    parser.add_argument(
        "--outlet", action="append", help="Seeded active slug; repeat to select several"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    try:
        sessions = sessionmaker(get_engine())
        with httpx.Client(trust_env=False) as client:
            summaries = ingest_sources(sessions, client, args.outlet)
    except SQLAlchemyError:
        print(
            json.dumps(
                {
                    "error": {
                        "code": "database_unavailable",
                        "message": "Could not load ingestion sources",
                    }
                }
            )
        )
        return 1
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps({"runs": summaries}, indent=2))
    return int(any(item["status"] in {"partial", "failed"} for item in summaries))


if __name__ == "__main__":
    raise SystemExit(main())
