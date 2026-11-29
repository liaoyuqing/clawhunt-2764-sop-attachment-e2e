"""Regenerate the pytest evidence: console log, JUnit XML and a self-contained HTML report.

Usage:  python scripts/run_checks.py

Exit code is pytest's own. It writes:
  docs/checks/pytest.log        full verbose console output
  reports/junit.xml             JUnit XML (tests=N failures=0)
  reports/e2e-report.html       standalone HTML report
  docs/checks/assertions.json   measured numbers (re-written by conftest at session end)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"
REPORTS = ROOT / "reports"


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    for stale in (REPORTS / "junit.xml", REPORTS / "e2e-report.html", CHECKS / "assertions.json"):
        if stale.exists():
            stale.unlink()

    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "MOCK_ALLOW_SEED": "1"}
    completed = subprocess.run(
        [
            sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider",
            "--junitxml=" + str(REPORTS / "junit.xml"),
            "--html=" + str(REPORTS / "e2e-report.html"), "--self-contained-html",
        ],
        cwd=ROOT,
        capture_output=True,
        env=env,
    )
    combined = (completed.stdout or b"").decode("utf-8", "replace")
    combined += (completed.stderr or b"").decode("utf-8", "replace")
    (CHECKS / "pytest.log").write_text(combined, encoding="utf-8", newline="\n")

    summary = [ln for ln in combined.splitlines() if " passed" in ln or " failed" in ln]
    print(f"exit={completed.returncode} summary={summary[-1].strip('= ') if summary else ''}")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
