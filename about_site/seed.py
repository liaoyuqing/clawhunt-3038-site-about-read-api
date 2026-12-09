"""Idempotent demo seeder with entirely fictional data.

Run: python -m about_site.seed
"""

from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import AboutBlock, AboutPage, AboutPageVersion, PartnerLink, Site, TimelineNode

ORG_ID = uuid.UUID("00000000-0000-4000-8000-000000000303")


MARKER_LINKS = (
    ("Fictional Link A", "https://partner-a.example.test/partner-a", 0),
    ("Fictional Link B", "JaVaScRiPt:alert(1)", 1),
    ("Fictional Link C", " javascript:void(0)", 2),
    ("Fictional Link D", "http://partner-d.example.test", 3),
    ("Fictional Link E", "data:text/html;base64,PHNjcmlwdD4=", 4),
    ("Fictional Link F", "/relative/path", 5),
    ("Fictional Link G", "  https://partner-g.example.test/about  ", 6),
    ("Fictional Link H", "HTTPS://partner-h.example.test/x?y=1", 7),
    ("Fictional Link I", "vbscript:msgbox(1)", 8),
    ("Fictional Link J", "//protocol-relative.example.test/x", 9),
    ("Fictional Link K", "https://user:pw@partner-k.example.test/", 10),
    ("Fictional Link L", "https:", 11),
)

MARKER_TIMELINE = (
    (2024, 12, "Founded (December 2024)"),
    (2024, None, "Charter drafted (2024, month unknown)"),
    (2022, None, "First site survey (2022, month unknown)"),
    (2025, 3, "Expansion phase three"),
    (2024, 3, "Spring meetup 2024"),
    (2021, 11, "Predecessor council"),
    (2024, 8, "Summer forum 2024"),
    (2025, None, "Pending milestone 2025"),
    (2024, 3, "Spring meetup 2024 (second entry, same key)"),
)


def _site(session: Session) -> Site:
    site = session.scalar(select(Site).where(Site.slug == "demo-member-space"))
    if site is None:
        site_uuid = uuid.uuid4()
        site = Site(
            id=site_uuid,
            org_id=ORG_ID,
            site_id=site_uuid,
            created_by="seed",
            slug="demo-member-space",
        )
        session.add(site)
        session.flush()
    return site


def reset(session: Session) -> None:
    session.execute(delete(TimelineNode))
    session.execute(delete(PartnerLink))
    session.execute(delete(AboutBlock))
    session.execute(delete(AboutPageVersion))
    session.execute(delete(AboutPage))
    session.execute(delete(Site))
    session.commit()


def _version(session: Session, site: Site, page: AboutPage, no: int, status: str, base: datetime) -> AboutPageVersion:
    v = AboutPageVersion(
        org_id=ORG_ID,
        site_id=site.id,
        page_id=page.id,
        version_no=no,
        status=status,
        published_at=base if status == "published" else None,
        created_at=base,
        updated_at=base,
        created_by="seed",
    )
    session.add(v)
    session.flush()
    return v


def seed(session: Session) -> dict[str, str]:
    reset(session)
    site = _site(session)
    now = datetime.now(timezone.utc)
    page = AboutPage(org_id=ORG_ID, site_id=site.id, title="About", created_by="seed", updated_at=now)
    session.add(page)
    session.flush()

    v0 = _version(session, site, page, 1, "archived", now - timedelta(days=90))
    session.add(
        AboutBlock(
            org_id=ORG_ID,
            site_id=site.id,
            version_id=v0.id,
            block_type="brand_story",
            position=0,
            content={"title": "Old story", "body": "<p>Archived copy</p>"},
            created_by="seed",
        )
    )

    v1 = _version(session, site, page, 2, "published", now - timedelta(days=30))
    draft = _version(session, site, page, 3, "draft", now - timedelta(hours=3))

    def block(version: AboutPageVersion, kind: str, position: int, content: dict, visible: bool = True) -> AboutBlock:
        b = AboutBlock(
            org_id=ORG_ID,
            site_id=site.id,
            version_id=version.id,
            block_type=kind,
            position=position,
            visible=visible,
            content=content,
            created_by="seed",
        )
        session.add(b)
        session.flush()
        return b

    hero = block(v1, "hero", 0, {"title": "Fictional Member Space", "body": {"tagline": "Connecting fictional industry peers"}})
    tl = block(v1, "timeline", 1, {"title": "Milestones"})
    pw = block(v1, "partner_wall", 2, {"title": "Partner wall"})
    bs = block(
        v1,
        "brand_story",
        3,
        {
            "title": "Our story",
            "body": (
                '<p class="lead" onclick="steal()">Since 2021 <b style="x">we</b> have grown.</p>'
                '<script>document.cookie</script>'
                '<img src=x onerror="alert(2)">'
                '<a href="javascript:alert(3)">bad link</a>'
                '<a href="https://fictional.example.test/news" target="_blank" rel="opener">good link</a>'
                "<iframe src='https://fictional.evil.test'></iframe>"
                "<ul><li>item &amp; note</li></ul>"
            ),
        },
    )
    block(v1, "hidden_note", 4, {"title": "Hidden", "body": "not for the public"}, visible=False)

    # Inserted deliberately out of order: sorting must not depend on insert order.
    insert_seq = {
        "Predecessor council": 1,
        "Founded (December 2024)": 2,
        "Expansion phase three": 3,
        "Spring meetup 2024": 4,
        "First site survey (2022, month unknown)": 5,
        "Pending milestone 2025": 6,
        "Summer forum 2024": 7,
        "Charter drafted (2024, month unknown)": 8,
        "Spring meetup 2024 (second entry, same key)": 9,
    }
    for year, month, title in MARKER_TIMELINE:
        created = now + timedelta(seconds=insert_seq[title])
        session.add(
            TimelineNode(
                org_id=ORG_ID,
                site_id=site.id,
                block_id=tl.id,
                year=year,
                month=month,
                title=title,
                description=f"{year} milestone",
                created_at=created,
                updated_at=created,
                created_by="seed",
            )
        )

    for name, url, pos in MARKER_LINKS:
        session.add(
            PartnerLink(
                org_id=ORG_ID,
                site_id=site.id,
                block_id=pw.id,
                partner_name=name,
                url=url,
                position=pos,
                created_by="seed",
            )
        )

    # Draft-only block, visible only through a valid preview token.
    block(draft, "brand_story", 0, {"title": "Draft story", "body": "<p>Draft only</p>"})
    block(draft, "timeline", 1, {"title": "Draft milestones"})

    page.published_version_id = v1.id
    session.add(page)
    session.commit()
    return {
        "site_slug": site.slug,
        "published_version": str(v1.id),
        "draft_version": str(draft.id),
        "published_block_ids": ",".join(str(x.id) for x in (hero, tl, pw, bs)),
    }


def main() -> None:
    from .config import Settings
    from .db import build_session_factory

    factory = build_session_factory(Settings.from_env())
    with factory() as session:
        info = seed(session)
    for k, v in info.items():
        sys.stdout.write(f"seed: {k}={v}\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()