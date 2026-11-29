"""Shared fixtures: one throwaway database, one live Uvicorn stub, one browser.

The stub runs the real ASGI app over a real HTTP socket, so every assertion in the
suite is a genuine request/response and every row is a real database row - nothing is
mocked at the return value level.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CHECKS_DIR = REPO_ROOT / "docs" / "checks"
SHOTS_DIR = REPO_ROOT / "docs" / "screenshots"
EVIDENCE_DIR = REPO_ROOT / "evidence"

MEASURED: dict[str, object] = {}


def record(key: str, value) -> None:
    """Collect a number that the run actually measured (written out at the end)."""
    MEASURED[key] = value


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def database_url(tmp_path_factory) -> str:
    """One throwaway database for the whole session.

    Default is a temporary SQLite file so the suite needs no server at all. Set
    SOP_TEST_DATABASE_URL to run the very same assertions against a real server - the
    build host verified them on PostgreSQL 16.4 with:
        SOP_TEST_DATABASE_URL=postgresql+psycopg://<user>:<pwd>@<host>:<port>/<db> \
            python -m pytest -q tests/e2e
    """
    override = os.environ.get("SOP_TEST_DATABASE_URL")
    if override:
        url = override
        from mock_sop_iam import db

        db.configure(url)
        db.Base.metadata.drop_all(bind=db._engine)
        db.create_all()
        return url
    folder = tmp_path_factory.mktemp("sop-db")
    url = "sqlite:///" + (folder / "sop.db").as_posix()
    os.environ["DATABASE_URL"] = url
    from mock_sop_iam import db

    db.configure(url)
    db.create_all()
    return url


@pytest.fixture(scope="session")
def base_url(database_url) -> str:
    import uvicorn

    from mock_sop_iam.app import create_app

    os.environ["MOCK_ALLOW_SEED"] = "1"
    port = free_port()
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while time.time() < deadline:
        if server.started:
            break
        time.sleep(0.05)
    if not server.started:
        pytest.fail("stub server did not start")
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture()
def seeded(base_url) -> dict:
    """A fresh fictional tenant per test: two members + one seven-step instance."""
    with httpx.Client(base_url=base_url, timeout=20.0) as client:
        response = client.post("/api/dev/seed")
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture()
def api(base_url, seeded) -> httpx.Client:
    with httpx.Client(
        base_url=base_url,
        timeout=30.0,
        headers={"Authorization": "Bearer " + seeded["mem_a"]["token"]},
    ) as client:
        yield client


@pytest.fixture(scope="session")
def browser(database_url):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as running:
        instance = running.chromium.launch(headless=True)
        yield instance
        instance.close()


@pytest.fixture()
def page(browser):
    context = browser.new_context(viewport={"width": 1440, "height": 960}, locale="zh-CN")
    tab = context.new_page()
    yield tab
    context.close()


@pytest.fixture()
def shot(page):
    def capture(relpath: str):
        target = REPO_ROOT / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target), full_page=True)
        record(f"screenshot::{relpath}", target.stat().st_size)
        return target

    return capture


def pytest_sessionfinish(session, exitstatus):
    CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"exitstatus": int(exitstatus), "measured": MEASURED}
    (CHECKS_DIR / "assertions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
