from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feeds import POLICIES
from app.ingest import ingest_sources
from app.models import Article, IngestionRun, Outlet
from app.seed import seed_outlets

FIXTURES = Path(__file__).parent / "fixtures"


def setup_sources(session):
    seed_outlets(session)
    connection = session.connection()
    return lambda: Session(bind=connection, join_transaction_mode="create_savepoint")


def test_failed_source_does_not_stop_other_sources_and_reruns_deduplicate(session):
    sessions = setup_sources(session)
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if request.url.host == "globalvoices.org":
            return httpx.Response(503)
        return httpx.Response(200, content=(FIXTURES / "metadata.rss").read_bytes())

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        first = ingest_sources(sessions, client, sleep=lambda _: None)
        second = ingest_sources(sessions, client, ["lse"], sleep=lambda _: None)
    failed, partial = first
    assert failed["outlet"] == "globalvoices" and failed["status"] == "failed"
    assert failed["error_code"] == "fetch_failed"
    assert partial["status"] == "partial"
    assert (
        partial["fetched"],
        partial["inserted"],
        partial["duplicates"],
        partial["rejected"],
    ) == (5, 2, 1, 2)
    assert (second[0]["inserted"], second[0]["duplicates"], second[0]["rejected"]) == (0, 3, 2)
    assert calls.count(POLICIES["globalvoices"].url) == 3
    session.expire_all()
    articles = session.scalars(select(Article)).all()
    assert len(articles) == 2
    assert all(article.full_text is None for article in articles)
    assert all(
        article.content_attribution and article.content_permission_url for article in articles
    )
    assert all(article.provenance["ingestion_run_id"] == partial["run_id"] for article in articles)
    runs = session.scalars(select(IngestionRun)).all()
    assert len(runs) == 3
    assert all(run.finished_at is not None for run in runs)
    assert all(run.finished_at >= run.started_at for run in runs)
    assert all(run.status != "running" for run in runs)
    assert any(article.published_at is None for article in articles)


def test_empty_and_all_rejected_feeds_have_distinct_status(session):
    sessions = setup_sources(session)
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, content=b"<rss><channel/></rss>")
        )
    ) as client:
        empty = ingest_sources(sessions, client, ["lse"])[0]
    assert empty["status"] == "succeeded" and empty["fetched"] == 0
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, content=b"<rss><channel><item/></channel></rss>")
        )
    ) as client:
        rejected = ingest_sources(sessions, client, ["lse"])[0]
    assert rejected["status"] == "failed"
    assert rejected["rejected"] == 1 and rejected["inserted"] == 0


def test_invalid_xml_records_safe_failure(session):
    sessions = setup_sources(session)
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"<secret-unfinished"))
    ) as client:
        summary = ingest_sources(sessions, client, ["lse"])[0]
    assert summary["error_code"] == "invalid_xml"
    session.expire_all()
    run = session.scalar(select(IngestionRun))
    assert run.status == "failed"
    assert "secret" not in run.error_message
    assert session.scalar(select(func.count()).select_from(Article)) == 0


def test_database_feed_changes_cannot_fetch_arbitrary_urls(session):
    sessions = setup_sources(session)
    lse = session.scalar(select(Outlet).where(Outlet.slug == "lse"))
    lse.feed_url = "http://127.0.0.1/private"
    session.flush()
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: pytest.fail("Unexpected request"))
    ) as client:
        summary = ingest_sources(sessions, client, ["lse"])[0]
    assert summary["status"] == "failed"
    assert summary["error_code"] == "unreviewed_source"


@pytest.mark.parametrize("slug", ["bbc", "not-a-real-outlet"])
def test_explicit_disabled_or_unknown_source_is_rejected_before_fetch(session, slug):
    sessions = setup_sources(session)
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda _: pytest.fail("Unexpected request"))
        ) as client,
        pytest.raises(ValueError, match="unknown or inactive"),
    ):
        ingest_sources(sessions, client, [slug])
    assert session.scalar(select(func.count()).select_from(IngestionRun)) == 0


def test_atom_success_persists_only_metadata(session):
    sessions = setup_sources(session)
    # Select a one-entry valid Atom fixture; the other supplied fixture entry is deliberately bad.
    body = (FIXTURES / "metadata.atom").read_bytes()
    body = body[: body.index(b"  <entry><title>Unsafe link")] + b"</feed>"
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    ) as client:
        summary = ingest_sources(sessions, client, ["globalvoices"])[0]
    assert summary["status"] == "succeeded"
    assert summary["inserted"] == 1 and summary["rejected"] == 0
    article = session.scalar(select(Article))
    assert article.authors == ["Chris Example"]
    assert article.provenance["format"] == "atom"
    assert article.full_text is None
