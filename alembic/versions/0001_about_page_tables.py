"""about page tables

Revision ID: 0001_about_page
Revises:
Create Date: 2026-12-09
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_about_page"
down_revision = None
branch_labels = None
depends_on = None


def _common() -> list[sa.Column]:
    return [
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "site",
        *_common(),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
    )
    op.create_table(
        "about_page",
        *_common(),
        sa.Column("title", sa.String(200), nullable=False, server_default="About"),
        sa.Column("published_version_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_table(
        "about_page_version",
        *_common(),
        sa.Column("page_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("about_page.id"), nullable=False),
        sa.Column("version_no", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_about_page_version_page_status", "about_page_version", ["page_id", "status"])
    op.create_foreign_key(
        "fk_about_page_published_version",
        "about_page",
        "about_page_version",
        ["published_version_id"],
        ["id"],
    )
    op.create_table(
        "about_block",
        *_common(),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("about_page_version.id"), nullable=False),
        sa.Column("block_type", sa.String(32), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("visible", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("content", postgresql.JSONB, nullable=False, server_default=sa.text("'{} '::jsonb")),
    )
    op.create_table(
        "timeline_node",
        *_common(),
        sa.Column("block_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("about_block.id"), nullable=False),
        sa.Column("year", sa.Integer, nullable=False),
        sa.Column("month", sa.Integer, nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
    )
    op.create_index("ix_timeline_node_block_year_month", "timeline_node", ["block_id", "year", "month"])
    op.create_table(
        "partner_link",
        *_common(),
        sa.Column("block_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("about_block.id"), nullable=False),
        sa.Column("partner_name", sa.String(120), nullable=False),
        sa.Column("url", sa.Text, nullable=True),
        sa.Column("position", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("partner_link")
    op.drop_table("timeline_node")
    op.drop_table("about_block")
    op.drop_constraint("fk_about_page_published_version", "about_page", type_="foreignkey")
    op.drop_table("about_page_version")
    op.drop_table("about_page")
    op.drop_table("site")
