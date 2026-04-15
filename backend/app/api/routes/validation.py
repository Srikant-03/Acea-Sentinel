# Browser validation and security scan endpoints

from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime

from app.core.auth import require_auth
from app.api.models import BrowserValidationRequest, URLValidationRequest, FileScanRequest
from app.api.helpers import check_command

from app.agents.sentinel import SentinelAgent
from app.core.filesystem import read_project_files, read_file, BASE_PROJECTS_DIR

router = APIRouter()


# ========================= BROWSER VALIDATION =========================

@router.post("/validate-browser/{project_id}", dependencies=[Depends(require_auth)])
async def validate_browser(project_id: str, request: BrowserValidationRequest):
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    from app.agents.browser_validation_agent import BrowserValidationAgent

    if not check_command("python -m playwright --version"):
        raise HTTPException(500, "playwright not installed on server")

    e2b = get_e2b_vscode_service()
    sandbox = e2b.get_sandbox(project_id)
    if not sandbox:
        raise HTTPException(400, "Run project first")

    agent = BrowserValidationAgent()
    return await agent.comprehensive_validate(
        url=sandbox["preview_url"],
        project_path=str(BASE_PROJECTS_DIR / project_id),
        validation_level=request.validation_level
    )


@router.post("/validate-browser/url", dependencies=[Depends(require_auth)])
async def validate_url(request: URLValidationRequest):
    from app.agents.browser_validation_agent import BrowserValidationAgent

    if not check_command("python -m playwright --version"):
        raise HTTPException(500, "playwright not installed on server")

    agent = BrowserValidationAgent()
    return await agent.comprehensive_validate(
        url=request.url,
        project_path="",
        validation_level=request.validation_level
    )


@router.post("/preview-browser-test/{project_id}", dependencies=[Depends(require_auth)])
async def run_preview_browser_test(project_id: str, request: BrowserValidationRequest):
    """
    Run browser validation on the live preview (REST alternative to Socket.IO).
    Uses PreviewBrowserTestService for URL resolution and structured reporting.
    """
    from app.services.preview_browser_test_service import get_preview_browser_test_service
    service = get_preview_browser_test_service()
    return await service.run_test(project_id, request.validation_level)


# ========================= SECURITY =========================

@router.post("/security-scan/{project_id}", dependencies=[Depends(require_auth)])
async def security_scan(project_id: str):
    if not check_command("bandit --version"):
        raise HTTPException(500, "bandit not installed on server")

    files = read_project_files(project_id)
    sentinel = SentinelAgent()
    return await sentinel.batch_audit(files)


@router.post("/security-scan/{project_id}/file", dependencies=[Depends(require_auth)])
async def security_scan_file(project_id: str, request: FileScanRequest):
    if not check_command("bandit --version"):
        raise HTTPException(500, "bandit not installed on server")

    content = read_file(project_id, request.file_path)
    sentinel = SentinelAgent()
    return await sentinel.audit_code(request.file_path, content)


@router.get("/security-scan/{project_id}/report", dependencies=[Depends(require_auth)])
async def security_report(project_id: str):
    files = read_project_files(project_id)
    sentinel = SentinelAgent()
    result = await sentinel.batch_audit(files)

    report = f"""# Security Scan Report
**Project ID:** {project_id}
**Scan Date:** {datetime.now().isoformat()}
**Status:** {result['status']}
"""
    return {"report": report}
