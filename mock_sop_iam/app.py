"""ASGI entry point for the S3-SOP / S2-IAM stub.

The workbench page is served for /sop/tasks/{id}; the JSON API lives under /api. The
stub implements exactly the contract the end-to-end suite exercises, so switching to
the real services only means pointing the fixtures at the real base URL.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from mock_sop_iam import db
from mock_sop_iam.routers import api as api_router
from mock_sop_iam.routers import dev as dev_router
from mock_sop_iam.service import ApiError

WEB = Path(__file__).resolve().parent / "web" / "index.html"


def create_app() -> FastAPI:
    application = FastAPI(
        title="S3-SOP / S2-IAM contract stub",
        version="1.0.0",
        description="Stand-in for the SOP engine, workbench and identity service used by the E2E suite.",
    )
    application.include_router(api_router.router)
    application.include_router(dev_router.router)

    @application.exception_handler(ApiError)
    async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"code": exc.code, "detail": exc.detail})

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "database": db.database_url().split(":")[0]}

    @application.get("/sop/tasks/{instance_id}", response_class=HTMLResponse)
    def task_page(instance_id: str) -> HTMLResponse:
        return HTMLResponse(WEB.read_text(encoding="utf-8"))

    return application


app = create_app()
