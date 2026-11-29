"""Start the stub, run the Playwright (TypeScript) suite, save the log, stop the stub.

Usage:  python scripts/run_playwright.py

Writes docs/checks/playwright.log and leaves the HTML report in
reports/playwright-html/ plus the JSON result in reports/playwright-results.json
(both configured in playwright.config.ts). Exit code is Playwright's own.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_health(port: int, timeout: float = 40.0) -> bool:
    import urllib.request

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def main() -> int:
    port = free_port()
    db_url = "sqlite:///" + (Path(tempfile.mkdtemp(prefix="sop-pw-db-")) / "sop.db").as_posix()
    env = {
        **os.environ,
        "MOCK_ALLOW_SEED": "1",
        "DATABASE_URL": db_url,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PW_BASE_URL": f"http://127.0.0.1:{port}",
        "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1",
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "mock_sop_iam"],
        cwd=ROOT,
        env={**env, "PORT": str(port)},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not wait_health(port):
            print("stub did not become healthy", file=sys.stderr)
            return 2
        completed = subprocess.run(
            ["npx", "playwright", "test"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            shell=(os.name == "nt"),
        )
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except Exception:
            server.kill()

    combined = (completed.stdout or b"").decode("utf-8", "replace")
    combined += (completed.stderr or b"").decode("utf-8", "replace")
    checks = ROOT / "docs" / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    (checks / "playwright.log").write_text(combined, encoding="utf-8", newline="\n")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    summary = [ln for ln in combined.splitlines() if "passed" in ln or "failed" in ln]
    print(summary[-1] if summary else "(no summary line)")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
