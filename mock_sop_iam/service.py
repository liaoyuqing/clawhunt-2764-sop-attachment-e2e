"""Business rules shared by the JSON API.

Keeping the adjudication here (not in the router) makes it obvious where each AC is
decided: AC1 (required attachment / 422), AC2 (raw bytes + sha256 round-trip),
AC3 (assignee check / 403), AC4 (seven completions -> completed + timeline).
"""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from mock_sop_iam.models import (
    Member,
    SopAttachment,
    SopInstance,
    SopStep,
    TimelineEvent,
    utc_now_iso,
)

JPEG_MAGIC = b"\xff\xd8\xff"
JPEG_E0I = b"\xff\xd9"
STEP_TEMPLATE = [
    # (seq, title, require_attachment, require_text, min_text_len)
    (1, "会员建档核对", False, False, 0),
    (2, "权益说明确认", False, False, 0),
    (3, "欢迎礼包发放", True, False, 0),
    (4, "空间导览讲解", False, False, 0),
    (5, "首次回访记录", False, True, 10),
    (6, "服务群邀请", False, False, 0),
    (7, "负责人签收", False, False, 0),
]


class ApiError(Exception):
    """Carries an HTTP status and a stable machine-readable code."""

    def __init__(self, status: int, code: str, detail):
        super().__init__(str(detail))
        self.status = status
        self.code = code
        self.detail = detail


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def create_member(db: Session, *, org_id: str, site_id: str, name: str, token: str, role: str = "member_manager") -> Member:
    member = Member(
        id=_new_id("mem"),
        org_id=org_id,
        site_id=site_id,
        name=name,
        role=role,
        token=token,
    )
    db.add(member)
    db.flush()
    return member


def create_instance(db: Session, *, org_id: str, site_id: str, assignee_id: str, title: str) -> SopInstance:
    instance = SopInstance(
        id=_new_id("sop"),
        org_id=org_id,
        site_id=site_id,
        assignee_id=assignee_id,
        title=title,
        status="in_progress",
    )
    db.add(instance)
    db.flush()
    for seq, step_title, need_att, need_text, min_len in STEP_TEMPLATE:
        db.add(
            SopStep(
                id=_new_id("step"),
                org_id=org_id,
                site_id=site_id,
                instance_id=instance.id,
                seq=seq,
                title=step_title,
                require_attachment=need_att,
                require_text=need_text,
                min_text_len=min_len,
                status="pending",
            )
        )
    db.flush()
    return instance


def get_instance_or_404(db: Session, instance_id: str, member: Member) -> SopInstance:
    instance = db.scalars(select(SopInstance).where(SopInstance.id == instance_id)).first()
    if instance is None:
        raise ApiError(404, "INSTANCE_NOT_FOUND", "SOP 实例不存在")
    # Data scope is two levels: org then site.
    if instance.org_id != member.org_id or instance.site_id != member.site_id:
        raise ApiError(404, "INSTANCE_NOT_FOUND", "SOP 实例不在当前数据范围内")
    return instance


def get_steps(db: Session, instance: SopInstance) -> list[SopStep]:
    return list(
        db.scalars(
            select(SopStep).where(SopStep.instance_id == instance.id).order_by(SopStep.seq)
        )
    )


def _require_assignee(instance: SopInstance, member: Member) -> None:
    """AC3: the actor must be the instance assignee, checked before anything else."""
    if instance.assignee_id != member.id:
        raise ApiError(403, "FORBIDDEN_NOT_ASSIGNEE", "当前登录人不是该实例负责人，不能操作此步骤")


def upload_attachment(
    db: Session,
    *,
    instance_id: str,
    seq: int,
    member: Member,
    filename: str,
    mime_type: str,
    content: bytes,
) -> SopAttachment:
    instance = get_instance_or_404(db, instance_id, member)
    _require_assignee(instance, member)
    step = db.scalars(
        select(SopStep).where(SopStep.instance_id == instance.id, SopStep.seq == seq)
    ).first()
    if step is None:
        raise ApiError(404, "STEP_NOT_FOUND", "SOP 步骤不存在")
    if not content:
        raise ApiError(422, "EMPTY_ATTACHMENT", "上传内容为空")
    if mime_type != "image/jpeg":
        raise ApiError(422, "ATTACHMENT_MIME", "只接受 image/jpeg 原始图片")
    lowered = (filename or "").lower()
    if lowered and not lowered.endswith((".jpg", ".jpeg")):
        raise ApiError(422, "ATTACHMENT_EXT", "附件扩展名必须是 .jpg 或 .jpeg")
    if not content.startswith(JPEG_MAGIC):
        raise ApiError(422, "ATTACHMENT_MAGIC", "文件头不是合法 JPEG")
    if not content.rstrip().endswith(JPEG_E0I):
        raise ApiError(422, "ATTACHMENT_TRUNCATED", "文件尾不是合法 JPEG 结束标记")
    # Store the exact uploaded bytes; never re-encode. AC2 depends on byte equality.
    stored = content  # bytes are stored verbatim
    attachment = SopAttachment(
        id=_new_id("file"),
        org_id=instance.org_id,
        site_id=instance.site_id,
        instance_id=instance.id,
        seq=seq,
        filename=filename or f"step{seq}.jpg",
        mime_type=mime_type,
        size=len(stored),
        sha256=sha256_hex(stored),
        content=stored,
        created_by=member.id,
    )
    db.add(attachment)
    db.flush()
    return attachment


def complete_step(db: Session, *, instance_id: str, seq: int, member: Member, text_record: str | None) -> dict:
    instance = get_instance_or_404(db, instance_id, member)
    _require_assignee(instance, member)  # AC3, before any state change
    step = db.scalars(
        select(SopStep).where(SopStep.instance_id == instance.id, SopStep.seq == seq)
    ).first()
    if step is None:
        raise ApiError(404, "STEP_NOT_FOUND", "SOP 步骤不存在")
    if step.status == "done":
        raise ApiError(409, "STEP_ALREADY_DONE", "该步骤已完成")
    if instance.status == "completed":
        raise ApiError(409, "INSTANCE_COMPLETED", "实例已完成")

    # AC1: required attachment gate.
    if step.require_attachment:
        attached = db.scalars(
            select(SopAttachment).where(
                SopAttachment.instance_id == instance.id, SopAttachment.seq == seq
            )
        ).first()
        if attached is None:
            raise ApiError(
                422,
                "STEP_ATTACHMENT_REQUIRED",
                [{"loc": ["body", "attachments"], "msg": "必填附件：第 %d 步「%s」需先上传照片" % (seq, step.title), "type": "value_error"}],
            )

    # AC1 (text variant): required text record with minimum length.
    if step.require_text:
        cleaned = (text_record or "").strip()
        if len(cleaned) < step.min_text_len:
            raise ApiError(
                422,
                "STEP_TEXT_REQUIRED",
                [{"loc": ["body", "text_record"], "msg": "必填文字记录：第 %d 步不少于 %d 字" % (seq, step.min_text_len), "type": "value_error"}],
            )
        step.text_record = cleaned

    step.status = "done"
    step.completed_by = member.id
    step.completed_at = utc_now_iso()
    step.updated_at = step.completed_at
    db.add(
        TimelineEvent(
            id=_new_id("evt"),
            org_id=instance.org_id,
            site_id=instance.site_id,
            instance_id=instance.id,
            seq=seq,
            event_type="sop_step_completed",
            actor_id=member.id,
            occurred_at=step.completed_at,
        )
    )
    db.flush()

    remaining = db.scalars(
        select(SopStep).where(SopStep.instance_id == instance.id, SopStep.status != "done")
    ).all()
    if not remaining:
        instance.status = "completed"
        instance.completed_at = utc_now_iso()
        instance.updated_at = instance.completed_at
        db.add(
            TimelineEvent(
                id=_new_id("evt"),
                org_id=instance.org_id,
                site_id=instance.site_id,
                instance_id=instance.id,
                seq=0,
                event_type="sop_instance_completed",
                actor_id=member.id,
                occurred_at=instance.completed_at,
            )
        )
    db.flush()
    return {"instance_id": instance.id, "seq": seq, "status": "done"}


def instance_payload(db: Session, instance: SopInstance) -> dict:
    steps = get_steps(db, instance)
    return {
        "id": instance.id,
        "org_id": instance.org_id,
        "site_id": instance.site_id,
        "title": instance.title,
        "assignee_id": instance.assignee_id,
        "status": instance.status,
        "completed_at": instance.completed_at,
        "steps": [
            {
                "id": s.id,
                "seq": s.seq,
                "title": s.title,
                "status": s.status,
                "require_attachment": s.require_attachment,
                "require_text": s.require_text,
                "min_text_len": s.min_text_len,
                "text_record": s.text_record,
                "completed_by": s.completed_by,
                "completed_at": s.completed_at,
                "attachments": [
                    {
                        "id": a.id,
                        "filename": a.filename,
                        "mime_type": a.mime_type,
                        "size": a.size,
                        "sha256": a.sha256,
                    }
                    for a in db.scalars(
                        select(SopAttachment).where(
                            SopAttachment.instance_id == instance.id, SopAttachment.seq == s.seq
                        )
                    )
                ],
            }
            for s in steps
        ],
    }


def timeline_payload(db: Session, org_id: str, instance_id: str | None = None) -> list[dict]:
    stmt = select(TimelineEvent).where(TimelineEvent.org_id == org_id)
    if instance_id:
        stmt = stmt.where(TimelineEvent.instance_id == instance_id)
    events = db.scalars(stmt.order_by(TimelineEvent.occurred_at, TimelineEvent.created_at))
    return [
        {
            "id": e.id,
            "instance_id": e.instance_id,
            "seq": e.seq,
            "event_type": e.event_type,
            "actor_id": e.actor_id,
            "occurred_at": e.occurred_at,
        }
        for e in events
    ]
