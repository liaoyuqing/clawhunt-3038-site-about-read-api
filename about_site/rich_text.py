"""Output-time allow-list sanitizer for brand_story rich text.

Historical rows may contain HTML that passes the save-time validator of an older release,
so the read path re-sanitizes every output: tags are rebuilt from an allow-list, unknown
tags are dropped while their text is kept, and attributes are kept only for allow-listed
names with non-script values.
"""

from __future__ import annotations

import html
from html.parser import HTMLParser

ALLOWED_TAGS = frozenset({"p", "br", "strong", "em", "b", "i", "u", "ul", "ol", "li", "blockquote", "a"})
ALLOWED_ATTRS = {"a": frozenset({"href", "title"})}
VOID_TAGS = frozenset({"br"})
DROP_WITH_CONTENT = frozenset({"script", "style", "iframe", "object", "embed", "noscript", "template", "title"})
DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:", "file:")
_CTRL = {i: None for i in range(0, 32) if i not in (9, 10, 13)}


def _attr_is_safe(name: str, value: str) -> bool:
    if name == "href":
        probe = value.translate(_CTRL).strip().lower()
        if probe.startswith(DANGEROUS_SCHEMES):
            return False
        return probe.startswith(("http://", "https://", "mailto:", "tel:", "/"))
    if name == "title":
        return True
    return False


class _AllowListParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.open: list[str] = []
        self.removed_tags: list[str] = []
        self.removed_attrs: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in DROP_WITH_CONTENT:
            self._drop_depth += 1
            self.removed_tags.append(tag)
            return
        if self._drop_depth:
            return
        if tag not in ALLOWED_TAGS:
            self.removed_tags.append(tag)
            return
        if tag in VOID_TAGS:
            self.parts.append(f"<{tag}>")
            return
        kept = []
        allowed = ALLOWED_ATTRS.get(tag, frozenset())
        for name, value in attrs:
            raw_value = "" if value is None else value
            if name in allowed and _attr_is_safe(name, raw_value):
                kept.append((name, raw_value.strip() if name == "href" else raw_value))
            else:
                self.removed_attrs.append(f"{tag}.{name}")
        rendered = "".join(f' {n}="{html.escape(v, quote=True)}"' for n, v in kept)
        self.parts.append(f"<{tag}{rendered}>")
        self.open.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID_TAGS or tag not in ALLOWED_TAGS:
            self.handle_starttag(tag, attrs)
        else:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in DROP_WITH_CONTENT:
            self._drop_depth = max(0, self._drop_depth - 1)
            return
        if self._drop_depth or tag not in ALLOWED_TAGS or tag in VOID_TAGS:
            return
        if tag in self.open:
            while self.open:
                top = self.open.pop()
                self.parts.append(f"</{top}>")
                if top == tag:
                    break

    def handle_data(self, data: str) -> None:
        if self._drop_depth:
            return
        self.parts.append(html.escape(data, quote=False))

    def close(self) -> None:
        super().close()
        while self.open:
            self.parts.append(f"</{self.open.pop()}>")


def sanitize_rich_text(raw: object) -> tuple[str, list[str], list[str]]:
    """Return (clean_html, removed_tags, removed_attrs)."""

    if raw is None:
        return "", [], []
    text = raw if isinstance(raw, str) else str(raw)
    parser = _AllowListParser()
    parser.feed(text)
    parser.close()
    return "".join(parser.parts), parser.removed_tags, parser.removed_attrs
