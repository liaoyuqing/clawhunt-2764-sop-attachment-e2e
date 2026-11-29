"""Test-only seeding endpoint.

Enabled only when MOCK_ALLOW_SEED=1 (the test server sets it). It builds one fresh
fictional tenant with two member managers and a seven-step SOP instance, so every
test - Python or Playwright - starts from the same known state without sharing rows.
"""
from __future__ import annotations

import os
import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session
from fastapi import Depends

from mock_sop_iam.db import get_session
from mock_sop_iam.service import create_instance, create_member

router = APIRouter(prefix="/api/dev", tags=["dev"])


def _guard() -> None:
    if os.environ.get("MOCK_ALLOW_SEED") != "1":
        raise HTTPException(status_code=404, detail="seed disabled")


@router.post("/seed")
def seed(db: Session = Depends(get_session)) -> dict:
    _guard()
    suffix = uuid.uuid4().hex[:10]
    org_id = f"org-{suffix}"
    site_id = f"site-{suffix}"
    mem_a = create_member(db, org_id=org_id, site_id=site_id, name="示例会员经理甲", token=f"tok-a-{suffix}")
    mem_b = create_member(db, org_id=org_id, site_id=site_id, name="示例会员经理乙", token=f"tok-b-{suffix}")
    instance = create_instance(db, org_id=org_id, site_id=site_id, assignee_id=mem_a.id, title="新会员 30 天欢迎 SOP（7 步）")
    db.commit()
    return {
        "org_id": org_id,
        "site_id": site_id,
        "instance_id": instance.id,
        "mem_a": {"id": mem_a.id, "name": mem_a.name, "token": mem_a.token},
        "mem_b": {"id": mem_b.id, "name": mem_b.name, "token": mem_b.token},
    }
