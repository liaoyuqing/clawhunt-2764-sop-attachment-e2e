"""End-to-end acceptance suite for order #2764 (SOP stepwise execution + attachment gate).

Eight independent cases, one per assertion the brief asks for plus the negative
controls that prove each guard really fires:

  AC1  missing required attachment -> button disabled (UI) and 422 (API)
  AC1' missing/short required text  -> 422
  AC2  attachment download sha256 == uploaded fixture sha256 (byte-identical)
  AC3  non-assignee completion      -> 403, no state change, then assignee 200
  AC4  all seven steps complete     -> instance completed, seven actor+time records,
                                       seven timeline events, non-decreasing time

The workbench is driven with Playwright; the server adjudication is driven by the
httpx client in tests/e2e/api_client.py against the same live stub. Every number in
docs/checks/assertions.json and docs/checks/ac-states.log is measured at run time.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.conftest import record
from tests.e2e.api_client import GIFT_JPEG, SopApiClient
from tests.e2e.fixtures.sop_fixture import (
    GIFT_JPEG_SHA256,
    GIFT_JPEG_SIZE,
    STEP5_MIN_TEXT,
    STEP_COUNT,
    build_sop_instance,
    load_seed,
)

pytestmark = pytest.mark.e2e

REPORTS = Path(__file__).resolve().parents[2] / "reports"
EVIDENCE = Path(__file__).resolve().parents[2] / "evidence"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def open_workbench(page, base_url: str, token: str, instance_id: str) -> None:
    page.goto(f"{base_url}/sop/tasks/{instance_id}?token={token}")
    expect(page.get_by_test_id("instance-id")).to_have_text(instance_id)


def api_for(base_url: str, token: str) -> SopApiClient:
    return SopApiClient(base_url, token)


def test_instance_bootstraps_with_seven_steps(base_url, seeded):
    """Baseline for AC4: a freshly seeded instance has exactly seven pending steps."""
    client = api_for(base_url, seeded["mem_a"]["token"])
    body = client.get_instance(seeded["instance_id"]).json()
    assert body["status"] == "in_progress", body
    assert len(body["steps"]) == STEP_COUNT, body["steps"]
    assert [s["seq"] for s in body["steps"]] == list(range(1, STEP_COUNT + 1))
    assert all(s["status"] == "pending" for s in body["steps"])
    assert all(s["completed_by"] is None and s["completed_at"] is None for s in body["steps"])
    record("ac4_step_count", len(body["steps"]))


def test_ac1_api_422_without_attachment(base_url, seeded):
    """AC1 (API): completing step 3 before uploading returns 422 with a required-attachment message."""
    client = api_for(base_url, seeded["mem_a"]["token"])
    response = client.complete_step(seeded["instance_id"], 3)
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == "STEP_ATTACHMENT_REQUIRED", body
    joined = json.dumps(body, ensure_ascii=False)
    assert "必填附件" in joined, joined

    # The step did not move, and no attachment ghost was written.
    after = client.get_instance(seeded["instance_id"]).json()
    step3 = next(s for s in after["steps"] if s["seq"] == 3)
    assert step3["status"] == "pending"
    assert step3["completed_at"] is None
    assert step3["attachments"] == []
    record("ac1_api_status", response.status_code)
    record("ac1_api_detail_has_required", "必填附件" in joined)


def test_ac1_ui_button_disabled_without_attachment(page, base_url, seeded, shot):
    """AC1 (UI): the complete button is disabled while step 3 has no attachment, then enabled after upload."""
    seed = load_seed(seeded)
    open_workbench(page, base_url, seed.mem_a["token"], seed.instance_id)

    btn = page.get_by_test_id("complete-btn-3")
    expect(btn).to_be_disabled()
    assert btn.get_attribute("aria-disabled") == "true"
    upload_list = page.get_by_test_id("upload-list-3")
    expect(upload_list.locator("li")).to_have_count(0)
    shot("evidence/step3-blocked.png")
    record("ac1_ui_btn_disabled", btn.is_disabled())
    record("ac1_ui_upload_count", upload_list.locator("li").count())

    # Upload the real 200 KiB JPEG through the page's own file input.
    page.get_by_test_id("file-input-3").set_input_files(str(GIFT_JPEG))
    expect(upload_list.locator("li")).to_have_count(1, timeout=15000)
    expect(btn).to_be_enabled()
    assert btn.get_attribute("aria-disabled") == "false"
    record("ac1_uploaded_btn_enabled", btn.is_enabled())


def test_ac2_attachment_sha256_roundtrip(base_url, seeded):
    """AC2: the downloaded bytes hash exactly to the uploaded fixture; no re-encoding, no padding."""
    client = api_for(base_url, seeded["mem_a"]["token"])
    uploaded = client.upload_attachment(seeded["instance_id"], 3)
    assert uploaded.status_code == 201, uploaded.text
    meta = uploaded.json()
    assert meta["mime_type"] == "image/jpeg"
    assert meta["size"] == GIFT_JPEG_SIZE

    listing = client.list_attachments(seeded["instance_id"], 3).json()["attachments"]
    assert len(listing) == 1
    download = client.download_bytes(listing[0]["id"])
    assert download.status_code == 200

    upload_hash = sha256_file(GIFT_JPEG)
    download_hash = hashlib.sha256(download.content).hexdigest()
    assert upload_hash == GIFT_JPEG_SHA256, (upload_hash, GIFT_JPEG_SHA256)
    assert download_hash == upload_hash, (download_hash, upload_hash)
    assert len(download.content) - GIFT_JPEG_SIZE == 0, (len(download.content), GIFT_JPEG_SIZE)

    REPORTS.mkdir(parents=True, exist_ok=True)
    log = (
        f"fixture        {GIFT_JPEG} ({GIFT_JPEG_SIZE} bytes)\n"
        f"fixture_sha256 {GIFT_JPEG_SHA256}\n"
        f"download_sha256 {download_hash}\n"
        f"size_delta     {len(download.content) - GIFT_JPEG_SIZE}\n"
        f"match          {download_hash == GIFT_JPEG_SHA256}\n"
    )
    (REPORTS / "attachment-hash.log").write_text(log, encoding="utf-8", newline="\n")
    record("ac2_download_sha256", download_hash)
    record("ac2_fixture_sha256", GIFT_JPEG_SHA256)
    record("ac2_size_delta", len(download.content) - GIFT_JPEG_SIZE)


def test_ac3_non_assignee_forbidden(base_url, seeded):
    """AC3: mem_b is authenticated but not the assignee -> 403, no state change; mem_a succeeds."""
    mem_b = api_for(base_url, seeded["mem_b"]["token"])
    forbidden = mem_b.complete_step(seeded["instance_id"], 1)
    assert forbidden.status_code == 403, forbidden.text
    body = forbidden.json()
    assert body["code"] == "FORBIDDEN_NOT_ASSIGNEE", body

    # Nothing changed: step 1 still pending, no actor/time, instance still in progress.
    after_b = mem_b.get_instance(seeded["instance_id"]).json()
    step1 = next(s for s in after_b["steps"] if s["seq"] == 1)
    assert step1["status"] == "pending"
    assert step1["completed_at"] is None
    assert step1["completed_by"] is None
    assert after_b["status"] == "in_progress"

    # Prove the block is about the person, not the endpoint: the assignee succeeds on the same call.
    mem_a = api_for(base_url, seeded["mem_a"]["token"])
    ok = mem_a.complete_step(seeded["instance_id"], 1)
    assert ok.status_code == 200, ok.text

    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "403-response.json").write_text(
        json.dumps({"status": forbidden.status_code, "body": body}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    record("ac3_status", forbidden.status_code)
    record("ac3_code", body["code"])
    record("ac3_completed_at_null", step1["completed_at"] is None)
    record("ac3_completed_by_unchanged", step1["completed_by"] is None)
    record("ac3_instance_status_after", after_b["status"])
    record("ac3_assignee_status", ok.status_code)


def test_step5_requires_text(page, base_url, seeded, shot):
    """AC1 (text variant): step 5 refuses fewer than ten characters, accepts a real record."""
    seed = load_seed(seeded)
    open_workbench(page, base_url, seed.mem_a["token"], seed.instance_id)

    # Short text via the API is refused.
    client = api_for(base_url, seed.mem_a["token"])
    short = client.complete_step(seed.instance_id, 5, text_record="太短")
    assert short.status_code == 422, short.text
    assert short.json()["code"] == "STEP_TEXT_REQUIRED"

    # The page's own button is disabled until ten characters are typed, then enabled.
    ta = page.get_by_test_id("text-input-5")
    btn = page.get_by_test_id("complete-btn-5")
    expect(btn).to_be_disabled()
    ta.fill("客户对礼包与空间导览非常满意，已约定两周后二次回访。")
    expect(btn).to_be_enabled()
    shot("evidence/step5-text.png")
    record("ac1_text_short_status", short.status_code)
    record("ac1_text_btn_enabled_after_typing", btn.is_enabled())


def test_ac4_full_walkthrough_completes(base_url, seeded):
    """AC4: seven completions -> completed instance, every step has actor+time, timeline has seven events."""
    client = api_for(base_url, seeded["mem_a"]["token"])
    instance_id = seeded["instance_id"]

    assert client.upload_attachment(instance_id, 3).status_code == 201
    for seq in range(1, STEP_COUNT + 1):
        text = "首次回访：客户对礼包与导览满意，约定两周后再次回访。" if seq == 5 else None
        response = client.complete_step(instance_id, seq, text_record=text)
        assert response.status_code == 200, (seq, response.text)

    final = client.get_instance(instance_id).json()
    assert final["status"] == "completed", final["status"]
    assert len(final["steps"]) == STEP_COUNT
    for step in final["steps"]:
        assert step["status"] == "done"
        assert step["completed_by"], step
        assert step["completed_at"], step
        datetime.fromisoformat(step["completed_at"])  # parseable, timezone-aware

    timeline = client.timeline(instance_id).json()
    done_events = [e for e in timeline["events"] if e["event_type"] == "sop_step_completed"]
    assert len(done_events) == STEP_COUNT, done_events
    stamps = [datetime.fromisoformat(e["occurred_at"]) for e in done_events]
    assert stamps == sorted(stamps), "timeline must be non-decreasing"

    record("ac4_status", final["status"])
    record("ac4_steps", len(final["steps"]))
    record("ac4_all_have_actor_time", all(s["completed_by"] and s["completed_at"] for s in final["steps"]))
    record("ac4_timeline_count", len(done_events))
    record("ac4_timeline_monotonic", stamps == sorted(stamps))


def test_guards_401_and_double_completion(page, base_url, seeded, shot):
    """Negative controls: no token -> 401; completing a done step -> 409; unknown step -> 404."""
    client = api_for(base_url, seeded["mem_a"]["token"])
    instance_id = seeded["instance_id"]

    # No credentials at all.
    import httpx

    with httpx.Client(base_url=base_url, timeout=20.0) as anon:
        assert anon.post(f"/api/sop/instances/{instance_id}/steps/1/complete", json={}).status_code == 401

    assert client.complete_step(instance_id, 1).status_code == 200
    assert client.complete_step(instance_id, 1).status_code == 409
    assert client.complete_step(instance_id, 99).status_code == 404

    # Capture the final, fully-completed timeline view for the third screenshot.
    for seq in [2, 4, 6, 7]:
        client.complete_step(instance_id, seq)
    client.upload_attachment(instance_id, 3)
    for seq in [3]:
        client.complete_step(instance_id, seq)
    client.complete_step(instance_id, 5, text_record="回访完成：客户满意，约定两周后复访。")
    open_workbench(page, base_url, seeded["mem_a"]["token"], instance_id)
    expect(page.get_by_test_id("instance-status")).to_have_text("completed")
    shot("evidence/timeline-completed.png")
    record("ac4_screenshot_timeline_items", page.get_by_test_id("timeline").locator("li").count())

def test_attachment_upload_rejects_non_image(base_url, seeded):
    """AC2 (guard): forged attachments are refused, and the download pins safe headers.

    A text payload wearing an image/jpeg label must die on the magic bytes; a real JPEG
    under a non-image extension must die on the extension; and the genuine download must
    carry its own content type plus nosniff so a browser never sniffs the bytes.
    """
    client = api_for(base_url, seeded["mem_a"]["token"])
    instance_id = seeded["instance_id"]

    with client._client() as http:
        bogus = http.post(
            f"/api/sop/instances/{instance_id}/steps/3/attachments",
            files={"file": ("note.jpg", b"this is not a jpeg payload", "image/jpeg")},
        )
    assert bogus.status_code == 422, bogus.text
    assert bogus.json()["code"] == "ATTACHMENT_MAGIC", bogus.text

    with client._client() as http:
        with open(GIFT_JPEG, "rb") as handle:
            wrong_ext = http.post(
                f"/api/sop/instances/{instance_id}/steps/3/attachments",
                files={"file": ("gift.txt", handle, "image/jpeg")},
            )
    assert wrong_ext.status_code == 422, wrong_ext.text
    assert wrong_ext.json()["code"] == "ATTACHMENT_EXT", wrong_ext.text

    assert client.upload_attachment(instance_id, 3).status_code == 201
    listing = client.list_attachments(instance_id, 3).json()["attachments"]
    with client._client() as http:
        download = http.get(f"/api/files/{listing[0]['id']}/download")
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("image/jpeg")
    assert download.headers["x-content-type-options"] == "nosniff"
    assert download.headers["content-disposition"].startswith("attachment;")

    record("ac2_forged_magic_status", bogus.status_code)
    record("ac2_forged_magic_code", bogus.json()["code"])
    record("ac2_wrong_extension_status", wrong_ext.status_code)
    record("ac2_wrong_extension_code", wrong_ext.json()["code"])
    record("ac2_download_content_type", download.headers["content-type"])
    record("ac2_download_nosniff", download.headers["x-content-type-options"])
