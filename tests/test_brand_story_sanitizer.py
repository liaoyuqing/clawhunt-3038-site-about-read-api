"""Output-time allow-list sanitizer for brand_story (historical dirty rows)."""

from __future__ import annotations

import pytest

from about_site.rich_text import sanitize_rich_text


def _story(client) -> dict:
    for block in client.get("/api/site/about").json()["blocks"]:
        if block["block_type"] == "brand_story":
            return block
    raise AssertionError("brand_story block missing")


def test_endpoint_strips_dirty_markup(client):
    story = _story(client)
    body = story["body"]
    for bad in ("<script", "<img", "onerror", "onclick", "javascript:", "<iframe", "style=", "target="):
        assert bad not in body.lower(), bad
    assert "<b>" in body and "<a href=" in body
    assert story["sanitizer_report"]["removed_tags"] >= 3
    assert story["sanitizer_report"]["bytes_after"] < story["sanitizer_report"]["bytes_before"]


def test_inline_output():
    raw = '<p onclick="x()">a<script>evil()</script><em>ok</em></p>'
    clean, tags, attrs = sanitize_rich_text(raw)
    assert clean == "<p>a<em>ok</em></p>"
    assert tags == ["script"]
    assert attrs == ["p.onclick"]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("<a href=\"javascript:alert(1)\">x</a>", "<a>x</a>"),
        ("<a href=\" https://a.example.test\">x</a>", '<a href="https://a.example.test">x</a>'),
        ("<a href=\"/local\">x</a>", '<a href="/local">x</a>'),
        ("<div><span>plain</span></div>", "plain"),
        ("a &amp; b", "a &amp; b"),
        ("<style>p{}</style>t", "t"),
        ("<svg onload=alert(1)>", ""),
        ("<p><b>unclosed", "<p><b>unclosed</b></p>"),
    ],
)
def test_allowlist_table(raw, expected):
    clean, _, _ = sanitize_rich_text(raw)
    assert clean == expected


def test_sanitize_preserves_plain_text():
    clean, tags, attrs = sanitize_rich_text("just text")
    assert (clean, tags, attrs) == ("just text", [], [])
