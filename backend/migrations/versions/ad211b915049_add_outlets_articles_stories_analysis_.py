"""Add outlets articles stories analysis and ingestion records"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "ad211b915049"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "outlets",
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("website_url", sa.String(length=2048), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("feed_url", sa.String(length=2048), nullable=True),
        sa.Column("feed_documentation_url", sa.String(length=2048), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("terms_url", sa.String(length=2048), nullable=True),
        sa.Column("reuse_notes", sa.Text(), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=True),
        sa.Column("access_status", sa.String(length=30), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "NOT is_active OR (access_status = 'permitted_metadata' AND feed_url IS NOT NULL AND terms_url IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_outlet_activation",
        ),
        sa.CheckConstraint(
            "access_status IN ('needs_review','permitted_metadata','permission_required')",
            name="ck_outlet_access_status",
        ),
        sa.CheckConstraint("country ~ '^[A-Z]{2}$'", name="ck_outlet_country"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "stories",
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("topic", sa.String(length=100), nullable=True),
        sa.Column("first_published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("latest_published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "first_published_at IS NULL OR latest_published_at IS NULL OR first_published_at <= latest_published_at",
            name="ck_story_dates",
        ),
        sa.CheckConstraint("length(trim(title)) > 0", name="ck_story_title"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_stories_latest_id",
        "stories",
        [sa.literal_column("latest_published_at DESC NULLS LAST"), "id"],
        unique=False,
    )
    op.create_index(op.f("ix_stories_topic"), "stories", ["topic"], unique=False)
    op.create_table(
        "articles",
        sa.Column("outlet_id", sa.Uuid(), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("original_url", sa.String(length=2048), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("source_guid", sa.Text(), nullable=True),
        sa.Column("headline", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("authors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("full_text", sa.Text(), nullable=True),
        sa.Column("content_permission_url", sa.String(length=2048), nullable=True),
        sa.Column("content_attribution", sa.Text(), nullable=True),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "url ~ '^https?://' AND original_url ~ '^https?://' AND source_url ~ '^https?://'",
            name="ck_article_urls",
        ),
        sa.CheckConstraint(
            "full_text IS NULL OR (content_permission_url IS NOT NULL AND length(trim(content_permission_url)) > 0 AND content_attribution IS NOT NULL AND length(trim(content_attribution)) > 0)",
            name="ck_article_full_text_permission",
        ),
        sa.CheckConstraint("length(trim(headline)) > 0", name="ck_article_headline"),
        sa.ForeignKeyConstraint(
            ["outlet_id"],
            ["outlets.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url"),
    )
    op.create_index(
        "ix_articles_outlet_published", "articles", ["outlet_id", "published_at"], unique=False
    )
    op.create_index(op.f("ix_articles_published_at"), "articles", ["published_at"], unique=False)
    op.create_table(
        "ingestion_runs",
        sa.Column("outlet_id", sa.Uuid(), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("fetched_count", sa.Integer(), nullable=False),
        sa.Column("inserted_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(status = 'running' AND finished_at IS NULL) OR (status <> 'running' AND finished_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_run_completion",
        ),
        sa.CheckConstraint(
            "status IN ('running','succeeded','partial','failed')", name="ck_run_status"
        ),
        sa.CheckConstraint(
            "fetched_count >= 0 AND inserted_count >= 0 AND duplicate_count >= 0 AND rejected_count >= 0 AND inserted_count + duplicate_count + rejected_count <= fetched_count",
            name="ck_run_counts",
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"],
            ["outlets.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_runs_outlet_started", "ingestion_runs", ["outlet_id", "started_at"], unique=False
    )
    op.create_table(
        "outlet_ratings",
        sa.Column("outlet_id", sa.Uuid(), nullable=False),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("original_label", sa.String(length=200), nullable=False),
        sa.Column("methodology_url", sa.String(length=2048), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("reuse_notes", sa.Text(), nullable=False),
        sa.Column("normalised_label", sa.String(length=30), nullable=True),
        sa.Column("mapping_methodology_url", sa.String(length=2048), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "normalised_label IS NULL OR normalised_label IN ('left','centre_left','centre','centre_right','right')",
            name="ck_rating_label",
        ),
        sa.CheckConstraint(
            "length(trim(source_name)) > 0 AND length(trim(original_label)) > 0 AND length(trim(methodology_url)) > 0 AND length(trim(source_url)) > 0 AND length(trim(attribution)) > 0 AND length(trim(reuse_notes)) > 0",
            name="ck_rating_sources",
        ),
        sa.CheckConstraint(
            "normalised_label IS NULL OR length(trim(mapping_methodology_url)) > 0 AND mapping_methodology_url IS NOT NULL",
            name="ck_rating_mapping",
        ),
        sa.ForeignKeyConstraint(
            ["outlet_id"],
            ["outlets.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("outlet_id", "source_url", "retrieved_at", name="uq_rating_snapshot"),
    )
    op.create_index(
        op.f("ix_outlet_ratings_outlet_id"), "outlet_ratings", ["outlet_id"], unique=False
    )
    op.create_table(
        "article_analyses",
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=True),
        sa.Column("method", sa.String(length=100), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column(
            "analysed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("text_basis", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("signals", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(status = 'available' AND reason IS NULL) OR (status = 'partial' AND reason IS NOT NULL AND reason = 'insufficient_text') OR (status = 'unavailable' AND reason IS NOT NULL AND reason IN ('not_processed','insufficient_text','processing_failed'))",
            name="ck_analysis_reason",
        ),
        sa.CheckConstraint(
            "input_fingerprint ~ '^[0-9a-f]{64}$' AND length(trim(method)) > 0 AND length(trim(version)) > 0",
            name="ck_analysis_version",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(signals) = 'array' AND (status <> 'unavailable' OR signals = '[]'::jsonb)",
            name="ck_analysis_signals",
        ),
        sa.CheckConstraint(
            "status = 'unavailable' OR jsonb_array_length(text_basis) > 0",
            name="ck_analysis_available_basis",
        ),
        sa.CheckConstraint(
            "status IN ('available','partial','unavailable')", name="ck_analysis_status"
        ),
        sa.CheckConstraint(
            'jsonb_typeof(text_basis) = \'array\' AND text_basis <@ \'["headline","description","full_text"]\'::jsonb',
            name="ck_analysis_basis",
        ),
        sa.ForeignKeyConstraint(
            ["article_id"],
            ["articles.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "article_id", "method", "version", "input_fingerprint", name="uq_analysis_input_version"
        ),
    )
    op.create_index(
        "ix_analysis_article_date", "article_analyses", ["article_id", "analysed_at"], unique=False
    )
    op.create_table(
        "story_articles",
        sa.Column("story_id", sa.Uuid(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("matching_method", sa.String(length=100), nullable=False),
        sa.Column("algorithm_version", sa.String(length=100), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at >= assigned_at", name="ck_assignment_dates"
        ),
        sa.CheckConstraint(
            "length(trim(matching_method)) > 0 AND length(trim(algorithm_version)) > 0",
            name="ck_assignment_method",
        ),
        sa.CheckConstraint("score >= 0 AND score <= 1", name="ck_assignment_score"),
        sa.ForeignKeyConstraint(
            ["article_id"],
            ["articles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["story_id"],
            ["stories.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_story_articles_article_id"), "story_articles", ["article_id"], unique=False
    )
    op.create_index(
        op.f("ix_story_articles_story_id"), "story_articles", ["story_id"], unique=False
    )
    op.create_index(
        "uq_article_active_story",
        "story_articles",
        ["article_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )


def downgrade():
    op.drop_index(
        "uq_article_active_story",
        table_name="story_articles",
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.drop_index(op.f("ix_story_articles_story_id"), table_name="story_articles")
    op.drop_index(op.f("ix_story_articles_article_id"), table_name="story_articles")
    op.drop_table("story_articles")
    op.drop_index("ix_analysis_article_date", table_name="article_analyses")
    op.drop_table("article_analyses")
    op.drop_index(op.f("ix_outlet_ratings_outlet_id"), table_name="outlet_ratings")
    op.drop_table("outlet_ratings")
    op.drop_index("ix_runs_outlet_started", table_name="ingestion_runs")
    op.drop_table("ingestion_runs")
    op.drop_index(op.f("ix_articles_published_at"), table_name="articles")
    op.drop_index("ix_articles_outlet_published", table_name="articles")
    op.drop_table("articles")
    op.drop_index(op.f("ix_stories_topic"), table_name="stories")
    op.drop_index("ix_stories_latest_id", table_name="stories")
    op.drop_table("stories")
    op.drop_table("outlets")
