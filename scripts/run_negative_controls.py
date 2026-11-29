"""Reverse controls: prove each guard actually fires.

For every acceptance criterion we copy the repository, remove (or weaken) exactly the
one piece of logic that implements it, and re-run the matching test. A guard that is
really doing its job must turn the test red once it is gone; if the test still passes,
the assertion was hollow. Results are written to docs/checks/negative-controls.log.

Usage:  python scripts/run_negative_controls.py
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = "mock_sop_iam/service.py"

MUTANTS = [
    {
        "ac": "AC1",
        "name": "remove required-attachment gate",
        "find": "        if attached is None:",
        "replace": "        if False and attached is None:  # MUTANT: gate removed",
        "test": "tests/e2e/test_sop_task_stepwise.py::test_ac1_api_422_without_attachment",
    },
    {
        "ac": "AC2",
        "name": "re-encode the uploaded image (Pillow quality 80)",
        "find": "    stored = content  # bytes are stored verbatim",
        "replace": "    import io as _io\n    from PIL import Image as _Image\n    _buf = _io.BytesIO()\n    _Image.open(_io.BytesIO(content)).save(_buf, format='JPEG', quality=80)\n    stored = _buf.getvalue()  # MUTANT: silently re-encoded",
        "test": "tests/e2e/test_sop_task_stepwise.py::test_ac2_attachment_sha256_roundtrip",
    },
    {
        "ac": "AC2",
        "name": "accept any bytes as a JPEG (magic and trailer checks removed)",
        "find": '    if not content.startswith(JPEG_MAGIC):\n        raise ApiError(422, "ATTACHMENT_MAGIC", "文件头不是合法 JPEG")\n    if not content.rstrip().endswith(JPEG_E0I):\n        raise ApiError(422, "ATTACHMENT_TRUNCATED", "文件尾不是合法 JPEG 结束标记")',
        "replace": "    if False:  # MUTANT: both byte checks removed\n        pass",
        "test": "tests/e2e/test_sop_task_stepwise.py::test_attachment_upload_rejects_non_image",
    },
    {
        "ac": "AC3",
        "name": "drop the assignee check on completion",
        "find": "    _require_assignee(instance, member)  # AC3, before any state change",
        "replace": "    pass  # MUTANT: assignee check removed",
        "test": "tests/e2e/test_sop_task_stepwise.py::test_ac3_non_assignee_forbidden",
    },
    {
        "ac": "AC4",
        "name": "leave the instance in_progress instead of completing it",
        "find": '        instance.status = "completed"',
        "replace": '        instance.status = "in_progress"  # MUTANT: never flips to completed',
        "test": "tests/e2e/test_sop_task_stepwise.py::test_ac4_full_walkthrough_completes",
    },
]

IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".venv", "node_modules", ".pytest_cache")


def run_case(mutant: dict) -> dict:
    work = Path(tempfile.mkdtemp(prefix="nc-"))
    copy = work / "repo"
    shutil.copytree(ROOT, copy, ignore=IGNORE)
    service = copy / SERVICE
    text = service.read_text(encoding="utf-8")
    if mutant["find"] not in text:
        return {"ac": mutant["ac"], "name": mutant["name"], "applied": False, "result": "ANCHOR_MISSING", "exit": -1}
    service.write_text(text.replace(mutant["find"], mutant["replace"], 1), encoding="utf-8")
    env = {"PYTHONPATH": str(copy), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", mutant["test"]],
        cwd=copy,
        capture_output=True,
        env={**__import__("os").environ, **env},
    )
    out = (completed.stdout or b"").decode("utf-8", "replace") + (completed.stderr or b"").decode("utf-8", "replace")
    lines = out.splitlines()
    # Grab the pytest "E   ..." assertion lines, which carry the real failure reason.
    e_lines = [ln.strip() for ln in lines if ln.lstrip().startswith("E ")]
    reason = " | ".join(e_lines[:3]) if e_lines else ""
    tail = [line for line in lines if re.search(r"\d+ (passed|failed)", line)]
    shutil.rmtree(work, ignore_errors=True)
    return {
        "ac": mutant["ac"],
        "name": mutant["name"],
        "applied": True,
        "exit": completed.returncode,
        "result": "RED (guard proven)" if completed.returncode != 0 else "STILL GREEN (hollow!)",
        "summary": (tail[-1].strip() if tail else ""),
        "reason": reason,
    }


def main() -> int:
    lines = []
    ok = True
    for mutant in MUTANTS:
        outcome = run_case(mutant)
        lines.append(
            f"[{outcome['ac']}] {outcome['name']}\n"
            f"    mutant applied : {outcome['applied']}\n"
            f"    pytest exit    : {outcome['exit']}\n"
            f"    verdict        : {outcome['result']}\n"
            f"    summary        : {outcome.get('summary', '')}\n"
            f"    failure reason : {outcome.get('reason', '')}\n"
        )
        if not outcome["applied"] or outcome["exit"] == 0:
            ok = False
    body = "Reverse controls (each guard removed -> matching test must fail)\n" + "=" * 60 + "\n" + "\n".join(lines)
    out_dir = ROOT / "docs" / "checks"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "negative-controls.log").write_text(body, encoding="utf-8", newline="\n")
    print(body)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
