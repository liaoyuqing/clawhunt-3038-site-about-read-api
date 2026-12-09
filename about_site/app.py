"""FastAPI application factory for GET /api/site/about."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .config import Settings
from .db import build_session_factory
from .preview_token import PreviewTokenChecker, StubPreviewTokenStore
from .schemas import AboutPageOut
from .service import (
    NoPublishedVersion,
    SiteNotFound,
    build_response,
    load_about_page,
    load_site,
    resolve_version,
)

log = logging.getLogger("about_site")

API_DESCRIPTION = """
Public read endpoint of the member-space website:

* `timeline` nodes are ordered by `year` ascending, then `month` ascending with rows whose
  `month` is empty placed first inside their year; equal keys keep insertion order.
* `partner_wall` links are emitted only when they are absolute `https` URLs; every other
  scheme (`javascript:`, `data:`, `http:`, relative paths, non-string values) is emitted as
  `null`, and `rel` is fixed to `noopener noreferrer nofollow`.
* `brand_story` HTML is re-sanitized against an allow-list on every read.
* Without `preview_token` only the published version is returned. An invalid token is
  rejected with HTTP 403. A valid token returns the latest draft version.
"""


def create_app(
    settings: Settings | None = None,
    session_factory=None,
    preview_checker: PreviewTokenChecker | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    factory = session_factory
    checker: PreviewTokenChecker = preview_checker or StubPreviewTokenStore()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal factory
        if factory is None:
            factory = build_session_factory(settings)
        yield

    app = FastAPI(
        title="Member Space Site API",
        version="1.0.0",
        description=API_DESCRIPTION,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.session_factory = factory
    app.state.preview_token_checker = checker

    def get_session(request: Request) -> Session:
        f = request.app.state.session_factory
        if f is None:
            f = build_session_factory(request.app.state.settings)
            request.app.state.session_factory = f
        return f()

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get(
        "/api/site/about",
        response_model=AboutPageOut,
        tags=["site"],
        summary="Read the published about page",
        responses={
            403: {"description": "preview_token was supplied but is invalid or expired"},
            404: {"description": "Unknown site slug"},
            409: {"description": "The site has no published about page version"},
        },
    )
    def read_about(
        request: Request,
        preview_token: str | None = Query(
            default=None,
            description="Preview token issued by the content-management workbench. Omit it to read the published version.",
        ),
    ) -> AboutPageOut:
        is_preview = False
        if preview_token is not None:
            if not request.app.state.preview_token_checker(preview_token):
                log.info("about: rejected invalid preview token")
                raise HTTPException(status_code=403, detail={"code": "invalid_preview_token"})
            is_preview = True

        session = get_session(request)
        try:
            site = load_site(session, request.app.state.settings.public_site_slug)
            page = load_about_page(session, site)
            version = resolve_version(session, page, preview=is_preview)
            return build_response(session, site, page, version, is_preview=is_preview)
        except SiteNotFound:
            raise HTTPException(status_code=404, detail={"code": "site_not_found"}) from None
        except NoPublishedVersion:
            raise HTTPException(status_code=409, detail={"code": "no_published_version"}) from None
        finally:
            session.close()

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

    return app


app = create_app(Settings.from_env())