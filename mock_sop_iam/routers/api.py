"""JSON API: instances, attachments, completion, timeline, session bootstrap."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from mock_sop_iam.db import get_session
from mock_sop_iam.deps import current_member
from mock_sop_iam.models import Member, SopAttachment
from mock_sop_iam.service import (
    ApiError,
    complete_step,
    get_instance_or_404,
    instance_payload,
    timeline_payload,
    upload_attachment,
)

router = APIRouter(prefix="/api", tags=["sop"])


@router.get("/me")
def me(member: Member = Depends(current_member)) -> dict:
    return {"id": member.id, "name": member.name, "org_id": member.org_id, "site_id": member.site_id, "role": member.role}


@router.get("/sop/instances/{instance_id}")
def get_instance(instance_id: str, member: Member = Depends(current_member), db: Session = Depends(get_session)) -> dict:
    instance = get_instance_or_404(db, instance_id, member)
    return instance_payload(db, instance)


@router.post("/sop/instances/{instance_id}/steps/{seq}/attachments")
async def post_attachment(
    instance_id: str,
    seq: int,
    file: UploadFile = File(...),
    member: Member = Depends(current_member),
    db: Session = Depends(get_session),
) -> JSONResponse:
    content = await file.read()
    attachment = upload_attachment(
        db,
        instance_id=instance_id,
        seq=seq,
        member=member,
        filename=file.filename or "",
        mime_type=file.content_type or "",
        content=content,
    )
    return JSONResponse(
        status_code=201,
        content={
            "id": attachment.id,
            "filename": attachment.filename,
            "mime_type": attachment.mime_type,
            "size": attachment.size,
            "sha256": attachment.sha256,
        },
    )


@router.get("/sop/instances/{instance_id}/steps/{seq}/attachments")
def list_attachments(instance_id: str, seq: int, member: Member = Depends(current_member), db: Session = Depends(get_session)) -> dict:
    instance = get_instance_or_404(db, instance_id, member)
    rows = db.scalars(
        select(SopAttachment).where(SopAttachment.instance_id == instance.id, SopAttachment.seq == seq)
    ).all()
    return {
        "attachments": [
            {"id": a.id, "filename": a.filename, "mime_type": a.mime_type, "size": a.size, "sha256": a.sha256}
            for a in rows
        ]
    }


@router.get("/files/{file_id}/download")
def download(file_id: str, member: Member = Depends(current_member), db: Session = Depends(get_session)) -> Response:
    attachment = db.scalars(select(SopAttachment).where(SopAttachment.id == file_id)).first()
    if attachment is None:
        raise ApiError(404, "FILE_NOT_FOUND", "附件不存在")
    if attachment.org_id != member.org_id:
        raise ApiError(404, "FILE_NOT_FOUND", "附件不在当前数据范围内")
    safe_name = attachment.filename.replace('"', "").replace("\\", "") or "attachment.jpg"
    return Response(
        content=bytes(attachment.content),
        media_type="image/jpeg",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            # Never let a browser sniff the stored bytes into another type.
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=0, no-store",
        },
    )


@router.post("/sop/instances/{instance_id}/steps/{seq}/complete")
async def complete(
    instance_id: str,
    seq: int,
    request: Request,
    member: Member = Depends(current_member),
    db: Session = Depends(get_session),
) -> dict:
    body: dict = {}
    if request.headers.get("content-type", "").startswith("application/json"):
        try:
            body = await request.json()
        except Exception:
            body = {}
    return complete_step(
        db,
        instance_id=instance_id,
        seq=seq,
        member=member,
        text_record=body.get("text_record") if isinstance(body, dict) else None,
    )


@router.get("/timeline")
def timeline(org_id: str = Query(default=""), instance_id: str = Query(default=""), member: Member = Depends(current_member), db: Session = Depends(get_session)) -> dict:
    scope = member.org_id
    events = timeline_payload(db, scope, instance_id or None)
    return {"events": events, "count": len(events)}
