"""AC3: published-only without a token; invalid token -> 403; valid token -> draft."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from about_site.preview_token import StubPreviewTokenStore

from .conftest import VALID_TOKEN


def test_without_token_returns_published_version(client, seeded):
    resp = client.get("/api/site/about")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "published"
    assert body["is_preview"] is False
    assert body["version_id"] == seeded["published_version"]
    assert body["version_id"] != seeded["draft_version"]


def test_without_token_no_draft_content_leaks(client):
    body = client.get("/api/site/about").json()
    titles = [b.get("title") for b in body["blocks"]]
    assert "Draft story" not in titles
    assert "Draft milestones" not in titles


def test_invalid_token_returns_403(client):
    resp = client.get("/api/site/about", params={"preview_token": "not-a-real-token"})
    assert resp.status_code == 403
    assert resp.json() == {"error": {"code": "invalid_preview_token"}}


def test_empty_token_is_treated_as_supplied_and_rejected(client):
    resp = client.get("/api/site/about", params={"preview_token": ""})
    assert resp.status_code == 403


def test_revoked_token_returns_403(client, token_store):
    assert client.get("/api/site/about", params={"preview_token": VALID_TOKEN}).status_code == 200
    token_store.revoke(VALID_TOKEN)
    assert client.get("/api/site/about", params={"preview_token": VALID_TOKEN}).status_code == 403


def test_valid_token_returns_draft(client, seeded):
    resp = client.get("/api/site/about", params={"preview_token": VALID_TOKEN})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "draft"
    assert body["is_preview"] is True
    assert body["version_id"] == seeded["draft_version"]
    assert [b["title"] for b in body["blocks"]][:2] == ["Draft story", "Draft milestones"]


def test_token_store_expiry():
    store = StubPreviewTokenStore(ttl=timedelta(minutes=5))
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    store.issue("abc", now=now)
    assert store.is_valid("abc", now=now + timedelta(minutes=4))
    assert not store.is_valid("abc", now=now + timedelta(minutes=6))
    assert not store.is_valid(None)
    assert not store.is_valid("  ")


def test_token_is_stored_hashed() -> None:
    store = StubPreviewTokenStore()
    store.issue("secret-value")
    assert all(len(k) == 64 for k in store._expires)
    assert "secret-value" not in store._expires
