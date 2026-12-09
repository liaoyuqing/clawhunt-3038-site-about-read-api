"""Read-side assembly for the about page.

Design notes
------------
* timeline ordering is done in pure Python on purpose: NULL months must sort before
  month 1 of the same year, which differs between databases for NULLS FIRST/LAST;
  ties are broken by insertion order (created_at, then id) so the result is stable.
* partner links are filtered at output time, never trusted from storage.
* brand_story HTML is re-sanitized at output time.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .link_safety import REL_VALUE, safe_partner_url
from .models import AboutBlock, AboutPage, AboutPageVersion, PartnerLink, Site, TimelineNode
from .rich_text import sanitize_rich_text
from .schemas import AboutPageOut, BlockOut, PartnerLinkOut, TimelineNodeOut


class SiteNotFound(LookupError):
    pass


class NoPublishedVersion(LookupError):
    pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def order_timeline(rows: list[TimelineNode]) -> list[TimelineNode]:
    """year asc, then month asc with NULL first, then insertion order."""

    return sorted(
        rows,
        key=lambda r: (r.year, 0 if r.month is None else r.month, r.created_at, str(r.id)),
    )


def _timeline_payload(rows: list[TimelineNode]) -> list[TimelineNodeOut]:
    ordered = order_timeline(rows)
    return [
        TimelineNodeOut(
            id=str(r.id),
            year=r.year,
            month=r.month,
            title=r.title,
            description=r.description,
        )
        for r in ordered
    ]


def _partner_payload(rows: list[PartnerLink]) -> tuple[list[PartnerLinkOut], int, int]:
    ordered = sorted(rows, key=lambda r: (r.position, r.created_at, str(r.id)))
    out: list[PartnerLinkOut] = []
    allowed = 0
    blocked = 0
    for r in ordered:
        url = safe_partner_url(r.url)
        if url is None:
            blocked += 1
        else:
            allowed += 1
        out.append(
            PartnerLinkOut(
                id=str(r.id),
                partner_name=r.partner_name,
                url=url,
                rel=REL_VALUE if url is not None else None,
                position=r.position,
            )
        )
    return out, allowed, blocked


def load_site(session: Session, slug: str) -> Site:
    site = session.scalar(select(Site).where(Site.slug == slug, Site.deleted_at.is_(None)))
    if site is None:
        raise SiteNotFound(slug)
    return site


def load_about_page(session: Session, site: Site) -> AboutPage:
    page = session.scalar(
        select(AboutPage)
        .where(AboutPage.site_id == site.id, AboutPage.deleted_at.is_(None))
        .options(selectinload(AboutPage.versions))
    )
    if page is None:
        raise NoPublishedVersion(str(site.id))
    return page


def resolve_version(session: Session, page: AboutPage, preview: bool) -> AboutPageVersion:
    if preview and page.published_version_id is not None:
        draft = session.scalar(
            select(AboutPageVersion)
            .where(
                AboutPageVersion.page_id == page.id,
                AboutPageVersion.status == "draft",
                AboutPageVersion.deleted_at.is_(None),
            )
            .order_by(AboutPageVersion.version_no.desc())
            .limit(1)
        )
        if draft is not None:
            return draft
    published = None
    if page.published_version_id is not None:
        published = session.get(AboutPageVersion, page.published_version_id)
    if published is None or published.deleted_at is not None:
        published = session.scalar(
            select(AboutPageVersion)
            .where(
                AboutPageVersion.page_id == page.id,
                AboutPageVersion.status == "published",
                AboutPageVersion.deleted_at.is_(None),
            )
            .order_by(AboutPageVersion.version_no.desc())
            .limit(1)
        )
    if published is None:
        raise NoPublishedVersion(str(page.id))
    return published


def build_response(
    session: Session,
    site: Site,
    page: AboutPage,
    version: AboutPageVersion,
    is_preview: bool,
) -> AboutPageOut:
    blocks = session.scalars(
        select(AboutBlock)
        .where(AboutBlock.version_id == version.id, AboutBlock.deleted_at.is_(None))
        .order_by(AboutBlock.position, AboutBlock.created_at)
    ).all()
    block_ids = [b.id for b in blocks]

    timeline_by_block: dict = defaultdict(list)
    partners_by_block: dict = defaultdict(list)
    if block_ids:
        for row in session.scalars(
            select(TimelineNode).where(TimelineNode.block_id.in_(block_ids), TimelineNode.deleted_at.is_(None))
        ):
            timeline_by_block[row.block_id].append(row)
        for row in session.scalars(
            select(PartnerLink).where(PartnerLink.block_id.in_(block_ids), PartnerLink.deleted_at.is_(None))
        ):
            partners_by_block[row.block_id].append(row)

    payload: list[BlockOut] = []
    for b in blocks:
        if not b.visible:
            continue
        content = b.content or {}
        item = BlockOut(id=str(b.id), block_type=b.block_type, position=b.position, title=content.get("title"))
        if b.block_type == "timeline":
            item.timeline = _timeline_payload(timeline_by_block.get(b.id, []))
        elif b.block_type == "partner_wall":
            item.partners, allowed, blocked = _partner_payload(partners_by_block.get(b.id, []))
            item.sanitizer_report = {"links_total": allowed + blocked, "links_allowed": allowed, "links_blocked": blocked}
        elif b.block_type == "brand_story":
            body = content.get("body") or ""
            clean, removed_tags, removed_attrs = sanitize_rich_text(body)
            item.body = clean
            item.sanitizer_report = {
                "removed_tags": len(removed_tags),
                "removed_attrs": len(removed_attrs),
                "bytes_before": len(body.encode("utf-8")),
                "bytes_after": len(clean.encode("utf-8")),
            }
        else:
            item.body = content.get("body")
        payload.append(item)

    return AboutPageOut(
        site_slug=site.slug,
        page_id=str(page.id),
        version_id=str(version.id),
        version_no=version.version_no,
        status="draft" if is_preview else "published",
        is_preview=is_preview,
        served_at=_now_iso(),
        blocks=payload,
    )