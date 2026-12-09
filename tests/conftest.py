"""Test fixtures.

PostgreSQL-first: when TEST_DATABASE_URL is set the schema is created on PostgreSQL 16 and
every test runs against it. Without it the suite falls back to SQLite so the checks stay
reproducible on a machine without a database.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from about_site.app import create_app  # noqa: E402
from about_site.config import Settings  # noqa: E402
from about_site.models import Base  # noqa: E402
from about_site.preview_token import StubPreviewTokenStore  # noqa: E402

VALID_TOKEN = "preview-token-fictional-0001"


@pytest.fixture(scope="session")
def engine_url() -> str:
    return os.getenv("TEST_DATABASE_URL") or "sqlite+pysqlite:///:memory:"


@pytest.fixture()
def session_factory(engine_url):
    if engine_url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        engine = create_engine(
            engine_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
    else:
        engine = create_engine(engine_url, pool_pre_ping=True, future=True)
    import about_site.models  # noqa: F401

    if engine.dialect.name == "postgresql":
        with engine.connect() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
            conn.commit()
        Base.metadata.create_all(engine)
    else:
        Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    yield factory
    engine.dispose()


@pytest.fixture()
def seeded(session_factory):
    from about_site.seed import seed

    with session_factory() as session:
        info = seed(session)
    return info


@pytest.fixture()
def token_store() -> StubPreviewTokenStore:
    store = StubPreviewTokenStore()
    store.issue(VALID_TOKEN)
    return store


@pytest.fixture()
def client(session_factory, seeded, token_store):
    settings = Settings(database_url="", public_site_slug="demo-member-space", preview_token_ttl_seconds=1800)
    app = create_app(settings=settings, session_factory=session_factory, preview_checker=token_store)
    with TestClient(app) as c:
        yield c