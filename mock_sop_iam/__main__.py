"""Run the stub directly:  python -m mock_sop_iam"""
from __future__ import annotations

import os

import uvicorn

from mock_sop_iam import db

if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL", db.DEFAULT_URL)
    db.configure(url)
    db.create_all()
    uvicorn.run("mock_sop_iam.app:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), reload=False)
