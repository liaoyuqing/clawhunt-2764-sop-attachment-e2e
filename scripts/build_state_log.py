"""Turn the measured assertions into a fixed-field state table.

docs/checks/ac-states.log has one line per (AC, state item) with the shape:
  AC | state_item | expected | measured | evidence_file

The values come from docs/checks/assertions.json, which the pytest run writes at
session end, so the log can never drift from the real numbers.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSERTIONS = ROOT / "docs" / "checks" / "assertions.json"
OUT = ROOT / "docs" / "checks" / "ac-states.log"

ROWS = [
    ("AC1", "ui_button_disabled_without_attachment", "true", "ac1_ui_btn_disabled", "evidence/step3-blocked.png"),
    ("AC1", "ui_upload_list_child_count", "0", "ac1_ui_upload_count", "evidence/step3-blocked.png"),
    ("AC1", "ui_button_enabled_after_upload", "true", "ac1_uploaded_btn_enabled", "evidence/step3-blocked.png"),
    ("AC1", "api_complete_without_attachment_status", "422", "ac1_api_status", "docs/checks/pytest.log"),
    ("AC1", "api_error_text_contains_required_attachment", "true", "ac1_api_detail_has_required", "docs/checks/pytest.log"),
    ("AC1", "text_step_short_record_status", "422", "ac1_text_short_status", "docs/checks/pytest.log"),
    ("AC1", "text_step_button_enabled_after_typing", "true", "ac1_text_btn_enabled_after_typing", "evidence/step5-text.png"),
    ("AC2", "fixture_sha256", "0a4121624797134dfb8683903c1f0ffcf81cd422f2f3fffe542b187836e226b1", "ac2_fixture_sha256", "tests/fixtures/gift-package-200k.jpg"),
    ("AC2", "download_sha256", "0a4121624797134dfb8683903c1f0ffcf81cd422f2f3fffe542b187836e226b1", "ac2_download_sha256", "reports/attachment-hash.log"),
    ("AC2", "download_size_minus_fixture", "0", "ac2_size_delta", "reports/attachment-hash.log"),
    ("AC2", "forged_payload_magic_status", "422", "ac2_forged_magic_status", "docs/checks/pytest.log"),
    ("AC2", "forged_payload_magic_code", "ATTACHMENT_MAGIC", "ac2_forged_magic_code", "docs/checks/pytest.log"),
    ("AC2", "wrong_extension_status", "422", "ac2_wrong_extension_status", "docs/checks/pytest.log"),
    ("AC2", "wrong_extension_code", "ATTACHMENT_EXT", "ac2_wrong_extension_code", "docs/checks/pytest.log"),
    ("AC2", "download_content_type", "image/jpeg", "ac2_download_content_type", "docs/checks/pytest.log"),
    ("AC2", "download_nosniff_header", "nosniff", "ac2_download_nosniff", "docs/checks/pytest.log"),
    ("AC3", "non_assignee_complete_status", "403", "ac3_status", "reports/403-response.json"),
    ("AC3", "non_assignee_error_code", "FORBIDDEN_NOT_ASSIGNEE", "ac3_code", "reports/403-response.json"),
    ("AC3", "step_completed_at_still_null", "true", "ac3_completed_at_null", "reports/403-response.json"),
    ("AC3", "step_completed_by_unchanged", "true", "ac3_completed_by_unchanged", "reports/403-response.json"),
    ("AC3", "instance_status_after_forbidden", "in_progress", "ac3_instance_status_after", "reports/403-response.json"),
    ("AC3", "assignee_same_endpoint_status", "200", "ac3_assignee_status", "docs/checks/pytest.log"),
    ("AC4", "instance_status", "completed", "ac4_status", "evidence/timeline-completed.png"),
    ("AC4", "step_count", "7", "ac4_steps", "docs/checks/pytest.log"),
    ("AC4", "all_steps_have_actor_and_time", "true", "ac4_all_have_actor_time", "docs/checks/pytest.log"),
    ("AC4", "timeline_step_completed_event_count", "7", "ac4_timeline_count", "evidence/timeline-completed.png"),
    ("AC4", "timeline_time_non_decreasing", "true", "ac4_timeline_monotonic", "evidence/timeline-completed.png"),
]


def main() -> int:
    measured = json.loads(ASSERTIONS.read_text(encoding="utf-8"))["measured"]
    lines = ["AC | state_item | expected | measured | evidence_file"]
    lines.append("-" * 88)
    ok = True
    for ac, item, expected, key, evidence in ROWS:
        actual = measured.get(key, "MISSING")
        lines.append(f"{ac} | {item} | {expected} | {actual} | {evidence}")
        if str(actual).lower() != str(expected).lower():
            ok = False
            lines.append(f"    !! MISMATCH for {key}")
    header = (
        f"state table (exitstatus={json.loads(ASSERTIONS.read_text(chr(117)+'tf-8'))['exitstatus']})\n"
    )
    OUT.write_text(header + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
