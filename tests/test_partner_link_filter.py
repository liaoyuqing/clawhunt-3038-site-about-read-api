"""AC2: only https partner links survive; everything else becomes null."""

from __future__ import annotations

import pytest

REL = "noopener noreferrer nofollow"


def _partners(client) -> list[dict]:
    for block in client.get("/api/site/about").json()["blocks"]:
        if block["block_type"] == "partner_wall":
            return block["partners"]
    raise AssertionError("partner_wall block missing")


def test_scheme_table(client):
    partners = {p["partner_name"]: p for p in _partners(client)}
    expectations = {
        "Fictional Link A": ("https://partner-a.example.test/partner-a", REL),
        "Fictional Link B": (None, None),
        "Fictional Link C": (None, None),
        "Fictional Link D": (None, None),
        "Fictional Link E": (None, None),
        "Fictional Link F": (None, None),
        "Fictional Link G": ("https://partner-g.example.test/about", REL),
        "Fictional Link H": ("HTTPS://partner-h.example.test/x?y=1", REL),
        "Fictional Link I": (None, None),
        "Fictional Link J": (None, None),
        "Fictional Link K": ("https://user:pw@partner-k.example.test/", REL),
        "Fictional Link L": (None, None),
    }
    for name, (url, rel) in expectations.items():
        assert partners[name]["url"] == url, name
        assert partners[name]["rel"] == rel, name


def test_javascript_and_http_are_null(client):
    partners = _partners(client)
    for p in partners:
        assert not (p["url"] or "").lower().startswith(("javascript:", "http:", "data:", "vbscript:"))
    assert partners[1]["url"] is None


@pytest.mark.parametrize("value", [None, 123, True, ["https://x.example.test"], {"a": 1}, "", "   "])
def test_non_string_and_blank_values_are_null(value):
    from about_site.link_safety import safe_partner_url

    assert safe_partner_url(value) is None


@pytest.mark.parametrize(
    "raw",
    [
        "JaVaScRiPt:alert(1)",
        " javascript:alert(1)",
        "\tjavascript:alert(1)",
        "javascript\n:alert(1)",
        "  HTTP://a.example.test",
        "data:text/html,<b>x</b>",
        "//a.example.test/x",
        "https:",
        "https://",
        "https://notahost",
        "ftp://a.example.test",
    ],
)
def test_unsafe_schemes_rejected(raw):
    from about_site.link_safety import safe_partner_url

    assert safe_partner_url(raw) is None


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("https://a.example.test", "https://a.example.test"),
        ("  HTTPS://A.example.test/x?a=1  ", "HTTPS://A.example.test/x?a=1"),
        ("https://a.example.test:8443/p", "https://a.example.test:8443/p"),
    ],
)
def test_https_variants_allowed(raw, expected):
    from about_site.link_safety import safe_partner_url

    assert safe_partner_url(raw) == expected


def test_every_link_carries_fixed_rel(client):
    for p in _partners(client):
        assert p["rel"] in (REL, None)
        assert (p["rel"] == REL) == (p["url"] is not None)
