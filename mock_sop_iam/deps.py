"""Authentication: a bearer token maps to a member row (stands in for S2-IAM)."""
from __future__ import annotations

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from mock_sop_iam.db import get_session
from mock_sop_iam.models import Member
from mock_sop_iam.service import ApiError


def current_member(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_session),
) -> Member:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        token = request.cookies.get("iam_token")
    if not token:
        raise ApiError(401, "MISSING_TOKEN", "缺少登录凭据")
    member = db.scalars(select(Member).where(Member.token == token)).first()
    if member is None:
        raise ApiError(401, "INVALID_TOKEN", "登录凭据无效")
    return member
