"""Live end-to-end check against a running server or via ASGI transport (no server needed).

Usage:
    python scripts/check_about.py --save docs/checks/about-response-published.json

It prints a fixed-field report the delivery notes quote: timeline order, partner link
decisions, brand_story sanitizer counters and the preview-token status codes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from about_site.seed import MARKER_LINKS, MARKER_TIMELINE  # noqa: E402


def _client():
    from fastapi.testclient import TestClient

    from about_site.app import create_app
    from about_site.config import Settings

    url = os.getenv("DATABASE_URL", "")
    if not url:
        raise SystemExit("DATABASE_URL is not set")
    factory = None
    from about_site.db import build_session_factory

    factory = build_session_factory(Settings.from_env())
    token = os.getenv("PREVIEW_TOKEN_VALUE")
    from about_site.preview_token import StubPreviewTokenStore

    store = StubPreviewTokenStore()
    store.issue(token or "preview-token-fictional-0001")
    checker = store
    app = create_app(settings=Settings.from_env(), session_factory=factory, preview_checker=checker)
    return TestClient(app)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", default="")
    args = parser.parse_args()
    token = os.getenv("PREVIEW_TOKEN_VALUE", "preview-token-fictional-0001")

    with _client() as client:
        published = client.get("/api/site/about")
        draft = client.get("/api/site/about", params={"preview_token": token})
        bad = client.get("/api/site/about", params={"preview_token": "wrong-token"})
        empty = client.get("/api/site/about", params={"preview_token": ""})

    body = published.json()
    blocks = {b["block_type"]: b for b in body["blocks"]}
    timeline = blocks["timeline"]["timeline"]
    partners = blocks["partner_wall"]["partners"]
    story = blocks["brand_story"]

    print(f"GET /api/site/about -> {published.status_code}")
    print(f"status={body['status']} version_no={body['version_no']} is_preview={body['is_preview']}")
    print(f"blocks={[b['block_type'] for b in body['blocks']]}")
    print(f"timeline_count={len(timeline)}")
    print("timeline_order=" + json.dumps([[n["year"], n["month"]] for n in timeline]))
    print("timeline_titles=" + json.dumps([n["title"] for n in timeline]))
    allowed = [p for p in partners if p["url"]]
    blocked = [p for p in partners if p["url"] is None]
    print(f"partner_total={len(partners)} allowed={len(allowed)} blocked={len(blocked)}")
    print("partner_decisions=" + json.dumps([[p["partner_name"], p["url"], p["rel"]] for p in partners]))
    print("sanitizer=" + json.dumps(story["sanitizer_report"]))
    print("brand_story_body=" + story["body"])
    print(f"preview_status={draft.status_code} preview_is_preview={draft.json().get('is_preview')}")
    print(f"invalid_token_status={bad.status_code} body={json.dumps(bad.json())}")
    print(f"empty_token_status={empty.status_code}")
    print(f"seeded_timeline={len(MARKER_TIMELINE)} seeded_links={len(MARKER_LINKS)}")

    if args.save:
        out = Path(args.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(published.json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"saved={out} bytes={out.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())