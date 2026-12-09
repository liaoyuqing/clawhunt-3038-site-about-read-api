"""AC1: timeline nodes stored in arbitrary order come back year/month ascending."""

from __future__ import annotations

import json

from about_site.seed import MARKER_TIMELINE


def _timeline(response_json: dict) -> list[dict]:
    for block in response_json["blocks"]:
        if block["block_type"] == "timeline":
            return block["timeline"]
    raise AssertionError("timeline block missing")


def test_timeline_sorted_by_year_then_month_with_null_first(client):
    resp = client.get("/api/site/about")
    assert resp.status_code == 200
    nodes = _timeline(resp.json())
    keys = [(n["year"], n["month"]) for n in nodes]
    assert len(nodes) == 9
    assert keys == [tuple(k) for k in [
        (2021, 11),
        (2022, None),
        (2024, None),
        (2024, 3),
        (2024, 3),
        (2024, 8),
        (2024, 12),
        (2025, None),
        (2025, 3),
    ]]
    print("AC1 order:", json.dumps(keys))


def test_timeline_null_month_comes_first_inside_its_year(client):
    nodes = _timeline(client.get("/api/site/about").json())
    y2024 = [n["month"] for n in nodes if n["year"] == 2024]
    assert y2024[0] is None
    assert y2024[1:] == [3, 3, 8, 12]


def test_timeline_is_monotonic(client):
    nodes = _timeline(client.get("/api/site/about").json())
    rank = [(n["year"], -1 if n["month"] is None else n["month"]) for n in nodes]
    assert rank == sorted(rank)


def test_timeline_equal_keys_keep_insertion_order(client):
    nodes = _timeline(client.get("/api/site/about").json())
    same = [n["title"] for n in nodes if (n["year"], n["month"]) == (2024, 3)]
    assert same == ["Spring meetup 2024", "Spring meetup 2024 (second entry, same key)"]


def test_timeline_order_pure_function_handles_large_shuffle():
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from uuid import uuid4

    from about_site.service import order_timeline

    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rows = [
        SimpleNamespace(year=2024, month=m, created_at=base + timedelta(minutes=i), id=uuid4())
        for i, m in enumerate([12, 1, None, 6, 3, None, 9])
    ]
    got = [r.month for r in order_timeline(rows)]
    assert got == [None, None, 1, 3, 6, 9, 12]