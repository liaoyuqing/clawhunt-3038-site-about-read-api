# clawhunt-3038-site-about-read-api

Member Space website about-page read API: `GET /api/site/about`.

It serves the published about page and covers three behaviours that the platform order
calls out explicitly:

| # | Behaviour |
| --- | --- |
| AC1 | `timeline` nodes are returned by `year`, then `month` ascending; nodes with an empty `month` come first inside their year; equal keys keep insertion order |
| AC2 | `partner_wall` links survive only when they are absolute `https` URLs; `javascript:`, `data:`, `http:`, relative and non-string values are returned as `null`; a surviving link also gets `rel = "noopener noreferrer nofollow"` |
| AC3 | Without `preview_token` only the published version is served; an invalid token returns `403`; a valid token serves the latest draft |

Additionally `brand_story` HTML is re-sanitized against an allow-list on every read, so dirty
rows written by an older release cannot reach the public page.

## Stack

Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 (the schema uses `JSONB` and
native `UUID`; pgvector is not used by this order but the database is the platform PG16
instance). Redis is not used by this read endpoint.

Business tables carry the platform column set: `id` (UUID), `org_id`, `site_id`,
`created_at`, `created_by`, `updated_at`, `deleted_at` (soft delete). No money columns are
involved.

## Install

```
python -m pip install -r requirements.txt
```

## Configuration

Configuration is read from environment variables only; nothing is committed.

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy URL for PostgreSQL 16, e.g. `postgresql+psycopg://<user>:<password>@<host>:<port>/<database>` |
| `SITE_SLUG` | Slug of the public site whose about page is served (default `demo-member-space`) |
| `PREVIEW_TOKEN_TTL_SECONDS` | TTL used by the preview-token stub (default 1800) |
| `TEST_DATABASE_URL` | Test-only URL; when set, pytest runs on PostgreSQL instead of the SQLite fallback |

## Database

```
python -m alembic upgrade head          # schema, revision 0001_about_page
python -m about_site.seed               # fictional demo data (idempotent)
```

## Run

```
python -m uvicorn about_site.app:app --port <port>
```

* `GET /api/site/about` - published version
* `GET /api/site/about?preview_token=<token>` - draft version, `403` when the token is invalid
* `GET /openapi.json` - OpenAPI 3.1 document (also committed as `docs/openapi.json`)

## Tests

```
python -m pytest -v                          # SQLite fallback, no database needed
TEST_DATABASE_URL=<pg-url> python -m pytest -v   # PostgreSQL 16
```

Both runs are green; the recorded output is in `docs/logs/pytest-sqlite.log` and
`docs/logs/pytest-postgres16.log`, the per-AC summary in `docs/checks/SUMMARY.md`.

## Behaviour details

### Timeline ordering

`about_site/service.py::order_timeline` sorts by the tuple `(year, month_or_0, created_at, id)`.
The sort runs in Python rather than in SQL so the NULL-month rule (first inside the year)
does not depend on a database-specific `NULLS FIRST` behaviour, and the `created_at`/`id`
tail makes the order total and stable, so equal keys keep the insertion order.

### Partner link filtering

`about_site/link_safety.py` normalises the stored value (strip, drop C0 control characters),
reads the scheme case-insensitively, requires `https`, and requires a non-empty dotted host.
A link that fails is emitted as `url: null, rel: null`; a link that passes is emitted with its
trimmed value and `rel: "noopener noreferrer nofollow"`. Filtering happens on every read, so
rows inserted before the rule existed are also covered.

### brand_story sanitizer

`about_site/rich_text.py` rebuilds the HTML from an allow-list (`p br strong em b i u ul ol li
blockquote a`). Unknown tags are dropped but their text is kept; `script`, `style`, `iframe`
and similar containers are dropped with their content; attributes other than `a.href` /
`a.title` are dropped; `href` must be `http`, `https`, `mailto`, `tel` or site-relative. The
`sanitizer_report` field of the block exposes the counters.

## Integration points with other orders

1. **Preview token tool (content-management workbench).** This order does not own that tool.
   `about_site/preview_token.py` defines the interface - any callable
   `(token: str | None) -> bool` - and ships an in-memory stub with the same observable
   contract (empty token invalid, expiry enforced, tokens stored as SHA-256 digests). To wire
   the real tool, replace the checker passed to `create_app(preview_checker=...)` in
   `about_site/app.py` with the workbench callable; the endpoint code does not change.
2. **Content management / publishing service.** Versions and blocks are read from the
   `about_page`, `about_page_version` and `about_block` tables that the CMS order writes.
   `about_page.published_version_id` is the single source of truth for "what is live"; the
   read path never publishes anything.
3. **Website frontend.** Consumes `rel` verbatim for `rel="..."` on the partner cards and
   must skip links whose `url` is `null`.

## Fictional data

All partner names, links and timeline entries come from `about_site/seed.py` and use the
reserved `.test` domain or obviously made-up names. No real person or company appears.

## Repository layout

```
about_site/        application package (app, service, link_safety, rich_text, preview_token, seed)
alembic/           migration 0001_about_page
tests/             pytest suite (54 cases)
scripts/check_about.py   live report generator used by docs/checks
docs/openapi.json        exported OpenAPI 3.1 document
docs/logs/               recorded pytest output
docs/checks/             per-AC report, sample response JSON, live check log
```
