"""Engine configuration.

The database URL is read from the DATABASE_URL environment variable only; when it is
unset the stub falls back to a throwaway SQLite file so the app can boot for a quick
manual look. Tests always inject their own URL through the fixture.
"""
from __future__ import annotations

import os
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DEFAULT_URL = "sqlite:///./.data/sop_iam.db"


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory: sessionmaker[Session] | None = None
_current_url: str = ""


def configure(url: str):
    """(Re)build the engine for a specific URL. Called once per test session."""
    global _engine, _session_factory, _current_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    _engine = create_engine(url, connect_args=connect_args, future=True)
    _session_factory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    _current_url = url
    return _engine


def database_url() -> str:
    if not _current_url:
        configure(os.environ.get("DATABASE_URL", DEFAULT_URL))
    return _current_url


def create_all() -> None:
    database_url()
    # Import the models so their tables are registered on Base.metadata first.
    from mock_sop_iam import models  # noqa: F401

    Base.metadata.create_all(bind=_engine)


def session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        configure(os.environ.get("DATABASE_URL", DEFAULT_URL))
    return _session_factory


def get_session() -> Iterator[Session]:
    factory = session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
