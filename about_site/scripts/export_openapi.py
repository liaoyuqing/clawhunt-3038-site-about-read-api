"""Write the OpenAPI document to docs/openapi.json (no database needed)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from about_site.app import create_app
from about_site.config import Settings


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/openapi.json")
    settings = Settings(database_url=os.getenv("DATABASE_URL", ""), public_site_slug="demo-member-space", preview_token_ttl_seconds=1800)
    app = create_app(settings=settings)
    spec = app.openapi()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    paths = ", ".join(sorted(spec["paths"]))
    schemas = spec["components"]["schemas"]
    print(f"openapi: wrote {out} ({out.stat().st_size} bytes)")
    print(f"openapi: version={spec['openapi']} paths={paths}")
    print(f"openapi: schemas={len(schemas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())