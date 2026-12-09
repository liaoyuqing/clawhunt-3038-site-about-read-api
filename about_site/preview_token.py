"""Stub of the content-management preview-token tool.

The real preview-token tool is owned by the CMS workbench order and is not part of this
order. This module defines the integration point: any callable with the signature
``is_valid(token: str | None) -> bool`` can be injected instead. The default stub keeps
the same observable contract the real tool has:

* an empty or missing token is never valid;
* a token is valid only while it has not expired;
* tokens are looked up by their SHA-256 digest, never by plaintext.

Wiring the real tool later requires a single line in ``about_site/app.py``:
``app.state.preview_token_checker = real_cms_tool.verify_about_preview_token``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol


class PreviewTokenChecker(Protocol):
    def __call__(self, token: str | None) -> bool: ...


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass
class StubPreviewTokenStore:
    """In-memory implementation used by tests and local runs."""

    ttl: timedelta = timedelta(minutes=30)
    _expires: dict[str, datetime] = field(default_factory=dict)

    def issue(self, token: str, now: datetime | None = None, ttl: timedelta | None = None) -> str:
        now = now or datetime.now(timezone.utc)
        self._expires[digest(token)] = now + (ttl if ttl is not None else self.ttl)
        return token

    def is_valid(self, token: str | None, now: datetime | None = None) -> bool:
        if not token or not token.strip():
            return False
        expires = self._expires.get(digest(token))
        if expires is None:
            return False
        now = now or datetime.now(timezone.utc)
        return now < expires

    def revoke(self, token: str) -> None:
        self._expires.pop(digest(token), None)

    def __call__(self, token: str | None) -> bool:
        return self.is_valid(token)


def allowlist_from(values: Iterable[str] | None) -> PreviewTokenChecker | None:
    """Fixed allow-list checker (used when the CMS tool is not wired in at all)."""

    if not values:
        return None
    allowed = frozenset(digest(v) for v in values if v)

    def checker(token: str | None) -> bool:
        return bool(token) and digest(token) in allowed

    return checker
