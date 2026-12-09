"""Response shape, OpenAPI contract and error paths."""

from __future__ import annotations

from about_site.app import create_app
from about_site.config import Settings


def test_openapi_declares_about_endpoint(client):
    spec = client.get("/openapi.json").json()
    op = spec["paths"]["/api/site/about"]["get"]
    assert [p["name"] for p in op["parameters"]] == ["preview_token"]
    assert "403" in op["responses"]
    schemas = spec["components"]["schemas"]
    assert "PartnerLinkOut" in schemas and "TimelineNodeOut" in schemas
    rel = schemas["PartnerLinkOut"]["properties"]["rel"]
    assert rel["default"] == "noopener noreferrer nofollow"


def test_published_response_shape(client):
    body = client.get("/api/site/about").json()
    assert set(body) == {"site_slug", "page_id", "version_id", "version_no", "status", "is_preview", "served_at", "blocks"}
    assert [b["block_type"] for b in body["blocks"]] == ["hero", "timeline", "partner_wall", "brand_story"]
    assert body["site_slug"] == "demo-member-space"


def test_blocks_are_ordered_by_position(client):
    positions = [b["position"] for b in client.get("/api/site/about").json()["blocks"]]
    assert positions == sorted(positions)


def test_unknown_site_returns_404(session_factory, seeded):
    settings = Settings(database_url="", public_site_slug="no-such-site", preview_token_ttl_seconds=60)
    app = create_app(settings=settings, session_factory=session_factory)
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        resp = c.get("/api/site/about")
    assert resp.status_code == 404
    assert resp.json() == {"error": {"code": "site_not_found"}}


def test_no_published_version_returns_409(session_factory, seeded):
    from sqlalchemy import update

    from about_site.models import AboutPage, AboutPageVersion

    with session_factory() as s:
        s.execute(update(AboutPage).values(published_version_id=None))
        s.execute(update(AboutPageVersion).values(status="archived"))
        s.commit()
    settings = Settings(database_url="", public_site_slug="demo-member-space", preview_token_ttl_seconds=60)
    app = create_app(settings=settings, session_factory=session_factory)
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        resp = c.get("/api/site/about")
    assert resp.status_code == 409
    assert resp.json() == {"error": {"code": "no_published_version"}}


def test_draft_preview_falls_back_to_published_when_no_draft(session_factory, seeded, token_store):
    from sqlalchemy import update

    from about_site.models import AboutPageVersion

    with session_factory() as s:
        s.execute(update(AboutPageVersion).where(AboutPageVersion.status == "draft").values(status="archived"))
        s.commit()
    settings = Settings(database_url="", public_site_slug="demo-member-space", preview_token_ttl_seconds=60)
    app = create_app(settings=settings, session_factory=session_factory, preview_checker=token_store)
    from fastapi.testclient import TestClient

    from .conftest import VALID_TOKEN

    with TestClient(app) as c:
        body = c.get("/api/site/about", params={"preview_token": VALID_TOKEN}).json()
    assert body["is_preview"] is True
    assert body["version_id"] == seeded["published_version"]