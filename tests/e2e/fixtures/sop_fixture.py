"""Fixture helpers for the seven-step SOP instance and the two member managers.

The fixture data is produced by the stub's /api/dev/seed endpoint (one fresh tenant
per test). This module centralises the shape so both the Python API tests and the
Playwright page test read the same object.
"""
from __future__ import annotations

from dataclasses import dataclass

# SHA-256 of tests/fixtures/gift-package-200k.jpg, pinned so AC2 compares against a
# constant that is checked into the repository rather than a value the run computes.
GIFT_JPEG_SHA256 = "95ac562af16453886c3ba90bc398bcc384076f584ef24773c92a7947b905704a"
GIFT_JPEG_SIZE = 205265  # bytes, 200 KiB target rounded up by JPEG entropy coding

STEP_COUNT = 7
STEP3_SEQ = 3  # 欢迎礼包发放 - required attachment
STEP5_SEQ = 5  # 首次回访记录 - required text record >= 10 chars
STEP5_MIN_TEXT = 10


@dataclass
class Seed:
    org_id: str
    site_id: str
    instance_id: str
    mem_a: dict
    mem_b: dict

    def as_dict(self) -> dict:
        return {
            "org_id": self.org_id,
            "site_id": self.site_id,
            "instance_id": self.instance_id,
            "mem_a": self.mem_a,
            "mem_b": self.mem_b,
        }


def load_seed(payload: dict) -> Seed:
    return Seed(
        org_id=payload["org_id"],
        site_id=payload["site_id"],
        instance_id=payload["instance_id"],
        mem_a=payload["mem_a"],
        mem_b=payload["mem_b"],
    )


def build_sop_instance(client) -> Seed:
    """Create one seven-step instance plus mem_a (assignee) and mem_b (bystander)."""
    response = client.post("/api/dev/seed")
    assert response.status_code == 200, response.text
    return load_seed(response.json())
