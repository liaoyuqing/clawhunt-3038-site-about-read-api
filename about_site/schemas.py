"""Response models (also the OpenAPI schema)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

REL_VALUE = "noopener noreferrer nofollow"


class TimelineNodeOut(BaseModel):
    id: str
    year: int
    month: int | None
    title: str
    description: str | None = None


class PartnerLinkOut(BaseModel):
    id: str
    partner_name: str
    url: str | None = Field(
        default=None,
        description="Absolute https URL, or null when the stored link fails the protocol check.",
    )
    rel: str | None = Field(
        default=REL_VALUE,
        description="Fixed link relation value; null only when url is null.",
    )
    position: int


class BlockOut(BaseModel):
    id: str
    block_type: str
    position: int
    title: str | None = None
    body: Any = None
    timeline: list[TimelineNodeOut] | None = None
    partners: list[PartnerLinkOut] | None = None
    sanitizer_report: dict[str, int] | None = None


class AboutPageOut(BaseModel):
    site_slug: str
    page_id: str
    version_id: str
    version_no: int
    status: Literal["published", "draft"]
    is_preview: bool
    served_at: str
    blocks: list[BlockOut]