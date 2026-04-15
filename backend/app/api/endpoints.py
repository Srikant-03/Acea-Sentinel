# ACEA Sentinel — API Router Aggregator
#
# This module aggregates all sub-routers into a single `router` object.
# main.py mounts this as: fastapi_app.include_router(endpoints.router, prefix="/api")
#
# Sub-routers:
#   auth.py        → /auth/*
#   generation.py  → /architect/*, /virtuoso/*, /sentinel/*, /autonomous/*
#   checkpoints.py → /checkpoints/*, /resume/*, /signatures/*, /artifacts/*, /metrics/*, /strategy/*
#   projects.py    → /projects/*, /update-file-ai/*, /debug/*, /generate-docs/*
#   execution.py   → /execute/*, /logs/*, /stop/*, /vscode/*, /test/*
#   validation.py  → /validate-browser/*, /preview-browser-test/*, /security-scan/*
#   studio.py      → /studio/*
#   release.py     → /release/*, /preview/*, /visual-*

from fastapi import APIRouter

from app.api.routes import (
    auth,
    generation,
    checkpoints,
    projects,
    execution,
    validation,
    studio,
    release,
)

router = APIRouter()

_sub_routers = [
    auth,
    generation,
    checkpoints,
    projects,
    execution,
    validation,
    studio,
    release,
]

for sub in _sub_routers:
    router.include_router(sub.router)
