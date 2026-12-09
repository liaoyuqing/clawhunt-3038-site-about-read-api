"""ORM models.

Every business table carries the platform-wide column set:
id (UUID), org_id, site_id, created_at, created_by, updated_at, deleted_at (soft delete).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PgUUID  # noqa: F401
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class UuidAsHex(TypeDecorator):
    """SQLite fallback storage: 32-char hex string <-> uuid.UUID."""

    impl = String(32)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(value).replace("-", "")

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


def UuidType():
    """CHAR(32) on SQLite (test fallback), native UUID on PostgreSQL."""
    return PgUUID(as_uuid=True).with_variant(UuidAsHex(), "sqlite")


class Base(DeclarativeBase):
    pass


class TenantMixin:
    id: Mapped[uuid.UUID] = mapped_column(UuidType(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(UuidType(), nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(UuidType(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Site(TenantMixin, Base):
    __tablename__ = "site"
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


class AboutPage(TenantMixin, Base):
    """One about page per site; published_version_id points at the live version."""

    __tablename__ = "about_page"
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="About")
    published_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UuidType(), ForeignKey("about_page_version.id", use_alter=True, name="fk_about_page_published_version"), nullable=True
    )
    versions: Mapped[list["AboutPageVersion"]] = relationship(
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="AboutPageVersion.version_no",
        foreign_keys="AboutPageVersion.page_id",
    )


class AboutPageVersion(TenantMixin, Base):
    __tablename__ = "about_page_version"
    page_id: Mapped[uuid.UUID] = mapped_column(UuidType(), ForeignKey("about_page.id"), nullable=False, index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    page: Mapped[AboutPage] = relationship(back_populates="versions", foreign_keys=[page_id])
    blocks: Mapped[list["AboutBlock"]] = relationship(
        back_populates="version", cascade="all, delete-orphan", order_by="AboutBlock.position"
    )
    __table_args__ = (Index("ix_about_page_version_page_status", "page_id", "status"),)


class AboutBlock(TenantMixin, Base):
    __tablename__ = "about_block"
    version_id: Mapped[uuid.UUID] = mapped_column(
        UuidType(), ForeignKey("about_page_version.id"), nullable=False, index=True
    )
    block_type: Mapped[str] = mapped_column(String(32), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    version: Mapped[AboutPageVersion] = relationship(back_populates="blocks")


class TimelineNode(TenantMixin, Base):
    """Inserted in arbitrary order; month is nullable (event without a known month)."""

    __tablename__ = "timeline_node"
    block_id: Mapped[uuid.UUID] = mapped_column(UuidType(), ForeignKey("about_block.id"), nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    __table_args__ = (Index("ix_timeline_node_block_year_month", "block_id", "year", "month"),)


class PartnerLink(TenantMixin, Base):
    __tablename__ = "partner_link"
    block_id: Mapped[uuid.UUID] = mapped_column(UuidType(), ForeignKey("about_block.id"), nullable=False, index=True)
    partner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)