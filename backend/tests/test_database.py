"""Opt-in PostgreSQL integration tests; run only against a disposable test database."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Article,
    ArticleAnalysis,
    IngestionRun,
    Outlet,
    OutletRating,
    Story,
    StoryArticle,
)
from app.seed import seed_outlets


@pytest.fixture
def session():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated, disposable PostgreSQL database")
    engine = create_engine(url)
    with engine.connect() as connection, connection.begin() as transaction:
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
    engine.dispose()


@pytest.fixture
def records(session):
    outlet = Outlet(slug="synthetic-test", name="Synthetic Test", website_url="https://example.com")
    session.add(outlet)
    session.flush()
    article = Article(
        outlet_id=outlet.id,
        url="https://example.com/article",
        original_url="https://example.com/article?tracking=1",
        source_url="https://example.com/feed",
        headline="Synthetic headline",
    )
    story = Story(title="Synthetic story")
    other_story = Story(title="Another synthetic story")
    session.add_all([article, story, other_story])
    session.flush()
    return outlet, article, story, other_story


def rejected(session, record, constraint):
    with pytest.raises(IntegrityError) as caught, session.begin_nested():
        session.add(record)
        session.flush()
    assert caught.value.orig.diag.constraint_name == constraint


def test_seed_is_idempotent_and_preserves_operator_state(session):
    seed_outlets(session)
    rows = session.scalars(select(Outlet)).all()
    ids = {row.slug: row.id for row in rows}
    assert len(rows) == 10
    assert {row.slug for row in rows if row.is_active} == {"lse", "globalvoices"}
    assert all(row.access_status == "permitted_metadata" for row in rows if row.is_active)
    lse = next(row for row in rows if row.slug == "lse")
    lse.is_active = False
    lse.access_status = "needs_review"
    sky = next(row for row in rows if row.slug == "sky")
    sky.access_status = "permission_required"
    session.flush()
    seed_outlets(session)
    session.expire_all()
    rows = session.scalars(select(Outlet).where(Outlet.slug.in_(ids))).all()
    assert {row.slug: row.id for row in rows} == ids
    assert next(row for row in rows if row.slug == "sky").access_status == "permission_required"
    lse = next(row for row in rows if row.slug == "lse")
    assert lse.is_active is False
    assert lse.access_status == "needs_review"
    assert session.scalar(select(func.count()).select_from(OutletRating)) == 0


def test_article_url_uniqueness_and_foreign_keys(session, records):
    outlet, article, *_ = records
    rejected(
        session,
        Article(
            outlet_id=outlet.id,
            url=article.url,
            original_url=article.url,
            source_url=article.source_url,
            headline="Duplicate",
        ),
        "articles_url_key",
    )
    rejected(
        session,
        Article(
            outlet_id=uuid4(),
            url="https://example.com/orphan",
            original_url=article.url,
            source_url=article.source_url,
            headline="Orphan",
        ),
        "articles_outlet_id_fkey",
    )
    assert article.published_at is None
    assert article.ingested_at.tzinfo is not None


def test_at_most_one_active_story_and_retained_history(session, records):
    _, article, story, other = records
    now = datetime.now(UTC)
    first = StoryArticle(
        story_id=story.id,
        article_id=article.id,
        score=0.8,
        matching_method="synthetic",
        algorithm_version="test-1",
        assigned_at=now,
    )
    session.add(first)
    session.flush()
    rejected(
        session,
        StoryArticle(
            story_id=other.id,
            article_id=article.id,
            score=0.7,
            matching_method="synthetic",
            algorithm_version="test-1",
        ),
        "uq_article_active_story",
    )
    first.ended_at = now + timedelta(seconds=1)
    session.flush()
    session.add(
        StoryArticle(
            story_id=other.id,
            article_id=article.id,
            score=0.7,
            matching_method="synthetic",
            algorithm_version="test-1",
            assigned_at=first.ended_at,
        )
    )
    session.flush()
    assert session.scalar(select(func.count()).select_from(StoryArticle)) == 2


def test_assignment_score_and_full_text_requirements(session, records):
    _, article, story, _ = records
    rejected(
        session,
        StoryArticle(
            story_id=story.id,
            article_id=article.id,
            score=1.2,
            matching_method="synthetic",
            algorithm_version="test-1",
        ),
        "ck_assignment_score",
    )
    rejected(
        session,
        Article(
            outlet_id=article.outlet_id,
            url="https://example.com/full",
            original_url=article.url,
            source_url=article.source_url,
            headline="Synthetic",
            full_text="Unlicensed test text",
        ),
        "ck_article_full_text_permission",
    )


def test_ratings_require_sources_and_explicit_mapping(session, records):
    outlet, *_ = records
    values = {
        "outlet_id": outlet.id,
        "source_name": "Synthetic rating fixture",
        "source_url": "https://example.com/rating",
        "original_label": "Original fixture label",
        "methodology_url": "https://example.com/method",
        "retrieved_at": datetime.now(UTC),
        "attribution": "Synthetic only",
        "reuse_notes": "Not a real rating",
    }
    rejected(session, OutletRating(**values, normalised_label="left"), "ck_rating_mapping")
    rejected(session, OutletRating(**{**values, "methodology_url": ""}), "ck_rating_sources")
    session.add(OutletRating(**values))
    session.flush()


@pytest.mark.parametrize(
    "changes,constraint",
    [
        ({"status": "unavailable", "reason": None}, "ck_analysis_reason"),
        ({"status": "partial", "reason": None}, "ck_analysis_reason"),
        (
            {"status": "unavailable", "reason": "not_processed", "signals": [{}]},
            "ck_analysis_signals",
        ),
        ({"text_basis": ["outlet_rating"]}, "ck_analysis_basis"),
        ({"text_basis": []}, "ck_analysis_available_basis"),
    ],
)
def test_analysis_availability_and_basis(session, records, changes, constraint):
    _, article, *_ = records
    values = {
        "article_id": article.id,
        "status": "available",
        "reason": None,
        "method": "synthetic",
        "version": "test-1",
        "input_fingerprint": "a" * 64,
        "text_basis": ["headline"],
        "signals": [],
    }
    rejected(session, ArticleAnalysis(**{**values, **changes}), constraint)


def test_analysis_versions_are_idempotent(session, records):
    _, article, *_ = records
    values = {
        "article_id": article.id,
        "status": "available",
        "method": "synthetic",
        "version": "test-1",
        "input_fingerprint": "a" * 64,
        "text_basis": ["headline"],
        "signals": [],
    }
    session.add(ArticleAnalysis(**values))
    session.flush()
    rejected(session, ArticleAnalysis(**values), "uq_analysis_input_version")
    session.add(ArticleAnalysis(**{**values, "version": "test-2"}))
    session.flush()


def test_ingestion_counters_and_completion(session, records):
    outlet, *_ = records
    rejected(
        session,
        IngestionRun(
            outlet_id=outlet.id,
            source_url="https://example.com/feed",
            inserted_count=1,
            fetched_count=0,
        ),
        "ck_run_counts",
    )
    rejected(
        session,
        IngestionRun(
            outlet_id=outlet.id, source_url="https://example.com/feed", status="succeeded"
        ),
        "ck_run_completion",
    )


def test_unreviewed_outlet_cannot_be_activated(session):
    rejected(
        session,
        Outlet(slug="unsafe", name="Synthetic", website_url="https://example.com", is_active=True),
        "ck_outlet_activation",
    )
