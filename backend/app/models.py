"""Prototype domain model. Ratings and article signals are deliberately independent."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Identity:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)


class Outlet(Identity, Base):
    __tablename__ = "outlets"
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    website_url: Mapped[str] = mapped_column(String(2048))
    country: Mapped[str] = mapped_column(String(2), default="GB")
    feed_url: Mapped[str | None] = mapped_column(String(2048))
    feed_documentation_url: Mapped[str | None] = mapped_column(String(2048))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_url: Mapped[str | None] = mapped_column(String(2048))
    reuse_notes: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str | None] = mapped_column(Text)
    access_status: Mapped[str] = mapped_column(String(30), default="needs_review")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        CheckConstraint("country ~ '^[A-Z]{2}$'", name="ck_outlet_country"),
        CheckConstraint(
            "access_status IN ('needs_review','permitted_metadata','permission_required')",
            name="ck_outlet_access_status",
        ),
        CheckConstraint(
            "NOT is_active OR (access_status = 'permitted_metadata' AND feed_url IS NOT NULL "
            "AND terms_url IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_outlet_activation",
        ),
    )


class OutletRating(Identity, Base):
    __tablename__ = "outlet_ratings"
    outlet_id: Mapped[UUID] = mapped_column(ForeignKey("outlets.id"), index=True)
    source_name: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(2048))
    original_label: Mapped[str] = mapped_column(String(200))
    methodology_url: Mapped[str] = mapped_column(String(2048))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attribution: Mapped[str] = mapped_column(Text)
    reuse_notes: Mapped[str] = mapped_column(Text)
    normalised_label: Mapped[str | None] = mapped_column(String(30))
    mapping_methodology_url: Mapped[str | None] = mapped_column(String(2048))
    __table_args__ = (
        UniqueConstraint("outlet_id", "source_url", "retrieved_at", name="uq_rating_snapshot"),
        CheckConstraint(
            "normalised_label IS NULL OR normalised_label IN "
            "('left','centre_left','centre','centre_right','right')",
            name="ck_rating_label",
        ),
        CheckConstraint(
            "normalised_label IS NULL OR "
            "length(trim(mapping_methodology_url)) > 0 AND mapping_methodology_url IS NOT NULL",
            name="ck_rating_mapping",
        ),
        CheckConstraint(
            "length(trim(source_name)) > 0 AND length(trim(original_label)) > 0 "
            "AND length(trim(methodology_url)) > 0 AND length(trim(source_url)) > 0 "
            "AND length(trim(attribution)) > 0 AND length(trim(reuse_notes)) > 0",
            name="ck_rating_sources",
        ),
    )


class IngestionRun(Identity, Base):
    __tablename__ = "ingestion_runs"
    outlet_id: Mapped[UUID] = mapped_column(ForeignKey("outlets.id"))
    source_url: Mapped[str] = mapped_column(String(2048))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="running")
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)
    inserted_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        Index("ix_runs_outlet_started", "outlet_id", "started_at"),
        CheckConstraint(
            "status IN ('running','succeeded','partial','failed')", name="ck_run_status"
        ),
        CheckConstraint(
            "(status = 'running' AND finished_at IS NULL) OR "
            "(status <> 'running' AND finished_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_run_completion",
        ),
        CheckConstraint(
            "fetched_count >= 0 AND inserted_count >= 0 AND duplicate_count >= 0 "
            "AND rejected_count >= 0 AND inserted_count + duplicate_count + rejected_count "
            "<= fetched_count",
            name="ck_run_counts",
        ),
    )


class Article(Identity, Base):
    __tablename__ = "articles"
    outlet_id: Mapped[UUID] = mapped_column(ForeignKey("outlets.id"))
    url: Mapped[str] = mapped_column(String(2048), unique=True)
    original_url: Mapped[str] = mapped_column(String(2048))
    source_url: Mapped[str] = mapped_column(String(2048))
    source_guid: Mapped[str | None] = mapped_column(Text)
    headline: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    authors: Mapped[list] = mapped_column(JSONB, default=list)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    full_text: Mapped[str | None] = mapped_column(Text)
    content_permission_url: Mapped[str | None] = mapped_column(String(2048))
    content_attribution: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict] = mapped_column(JSONB, default=dict)
    __table_args__ = (
        Index("ix_articles_outlet_published", "outlet_id", "published_at"),
        CheckConstraint("length(trim(headline)) > 0", name="ck_article_headline"),
        CheckConstraint(
            "url ~ '^https?://' AND original_url ~ '^https?://' AND source_url ~ '^https?://'",
            name="ck_article_urls",
        ),
        CheckConstraint(
            "full_text IS NULL OR (content_permission_url IS NOT NULL AND "
            "length(trim(content_permission_url)) > 0 AND content_attribution IS NOT NULL "
            "AND length(trim(content_attribution)) > 0)",
            name="ck_article_full_text_permission",
        ),
    )


class Story(Identity, Base):
    __tablename__ = "stories"
    title: Mapped[str] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(100), index=True)
    first_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    latest_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        Index("ix_stories_latest_id", text("latest_published_at DESC NULLS LAST"), "id"),
        CheckConstraint("length(trim(title)) > 0", name="ck_story_title"),
        CheckConstraint(
            "first_published_at IS NULL OR latest_published_at IS NULL OR "
            "first_published_at <= latest_published_at",
            name="ck_story_dates",
        ),
    )


class StoryArticle(Identity, Base):
    __tablename__ = "story_articles"
    story_id: Mapped[UUID] = mapped_column(ForeignKey("stories.id"), index=True)
    article_id: Mapped[UUID] = mapped_column(ForeignKey("articles.id"), index=True)
    score: Mapped[float] = mapped_column(Float)
    matching_method: Mapped[str] = mapped_column(String(100))
    algorithm_version: Mapped[str] = mapped_column(String(100))
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        Index(
            "uq_article_active_story",
            "article_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_assignment_score"),
        CheckConstraint("ended_at IS NULL OR ended_at >= assigned_at", name="ck_assignment_dates"),
        CheckConstraint(
            "length(trim(matching_method)) > 0 AND length(trim(algorithm_version)) > 0",
            name="ck_assignment_method",
        ),
    )


class ArticleAnalysis(Identity, Base):
    __tablename__ = "article_analyses"
    article_id: Mapped[UUID] = mapped_column(ForeignKey("articles.id"))
    status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(String(40))
    method: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(100))
    analysed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    text_basis: Mapped[list] = mapped_column(JSONB, default=list)
    signals: Mapped[list] = mapped_column(JSONB, default=list)
    input_fingerprint: Mapped[str] = mapped_column(String(64))
    __table_args__ = (
        UniqueConstraint(
            "article_id", "method", "version", "input_fingerprint", name="uq_analysis_input_version"
        ),
        Index("ix_analysis_article_date", "article_id", "analysed_at"),
        CheckConstraint(
            "status IN ('available','partial','unavailable')", name="ck_analysis_status"
        ),
        CheckConstraint(
            "(status = 'available' AND reason IS NULL) OR "
            "(status = 'partial' AND reason IS NOT NULL AND reason = 'insufficient_text') OR "
            "(status = 'unavailable' AND reason IS NOT NULL AND reason IN "
            "('not_processed','insufficient_text','processing_failed'))",
            name="ck_analysis_reason",
        ),
        CheckConstraint(
            "jsonb_typeof(text_basis) = 'array' AND "
            'text_basis <@ \'["headline","description","full_text"]\'::jsonb',
            name="ck_analysis_basis",
        ),
        CheckConstraint(
            "jsonb_typeof(signals) = 'array' AND "
            "(status <> 'unavailable' OR signals = '[]'::jsonb)",
            name="ck_analysis_signals",
        ),
        CheckConstraint(
            "status = 'unavailable' OR jsonb_array_length(text_basis) > 0",
            name="ck_analysis_available_basis",
        ),
        CheckConstraint(
            "input_fingerprint ~ '^[0-9a-f]{64}$' AND "
            "length(trim(method)) > 0 AND length(trim(version)) > 0",
            name="ck_analysis_version",
        ),
    )
