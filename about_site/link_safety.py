"""Partner-wall outbound link safety.

Policy: only absolute ``https`` URLs may leave the API. Anything else is replaced by
``None`` so the frontend cannot accidentally render an active link. The decision is
case-insensitive and whitespace-insensitive, because stored links routinely contain
leading/trailing blanks and mixed-case schemes (``JaVaScRiPt:``, `` javascript:``).
"""

from __future__ import annotations

ALLOWED_SCHEME = "https"
REL_VALUE = "noopener noreferrer nofollow"

_CONTROL = {i: None for i in range(0, 32)}


def normalize(raw: object) -> str | None:
    """Trim outer blanks and drop C0 control characters browsers ignore anyway."""

    if not isinstance(raw, str):
        return None
    cleaned = raw.translate(_CONTROL).strip()
    if not cleaned:
        return None
    return cleaned


def scheme_of(cleaned: str) -> str | None:
    head = cleaned.split("/", 1)[0]
    if ":" not in head:
        return None
    return head.split(":", 1)[0].strip().lower()


def is_safe_partner_url(raw: object) -> bool:
    cleaned = normalize(raw)
    if cleaned is None:
        return False
    if scheme_of(cleaned) != ALLOWED_SCHEME:
        return False
    rest = cleaned.split(":", 1)[1]
    host = rest.lstrip("/").split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if "@" in host:
        host = host.rsplit("@", 1)[1]
    host = host.split(":", 1)[0]
    return bool(host) and "." in host


def safe_partner_url(raw: object) -> str | None:
    """Return the trimmed link when it passes the https check, otherwise ``None``."""

    if not is_safe_partner_url(raw):
        return None
    return normalize(raw)


def relation_for(raw: object) -> str | None:
    return REL_VALUE if is_safe_partner_url(raw) else None