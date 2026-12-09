"""Runtime configuration.

Everything that varies per deployment is read from environment variables only; no secret
is ever committed. The database URL carries a credential, so it is injected as
DATABASE_URL at run time and never written to a file in this repository.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    public_site_slug: str
    preview_token_ttl_seconds: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", ""),
            public_site_slug=os.getenv("SITE_SLUG", "demo-member-space"),
            preview_token_ttl_seconds=int(os.getenv("PREVIEW_TOKEN_TTL_SECONDS", "1800")),
        )
