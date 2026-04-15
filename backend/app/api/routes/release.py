# Release agent, preview proxy, and visual artifacts endpoints

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
import os

from app.core.auth import require_auth
from app.api.models import PreviewRequest, ReleaseRequest
from app.api.helpers import _load_blueprint

from app.core.filesystem import BASE_PROJECTS_DIR

router = APIRouter()


# ========================= PREVIEW PROXY =========================

@router.post("/preview/{project_id}", dependencies=[Depends(require_auth)])
async def create_preview_session(project_id: str, request: PreviewRequest = None):
    """Create a managed preview session with semantic URL."""
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    from app.services.preview_proxy_service import get_preview_proxy_service
    
    e2b_service = get_e2b_vscode_service()
    proxy_service = get_preview_proxy_service()
    
    sandbox_info = e2b_service.get_sandbox(project_id)
    if not sandbox_info:
        raise HTTPException(400, "No active sandbox for project. Execute project first.")
    
    timeout = request.timeout_minutes if request else 30
    session = await proxy_service.create_preview_session(
        project_id=project_id,
        sandbox_url=sandbox_info.get("preview_url", ""),
        sandbox_port=3000,
        timeout_minutes=timeout
    )
    
    return {
        "session_id": session.session_id,
        "preview_url": proxy_service.get_semantic_url(session.session_id),
        "expires_at": session.expires_at.isoformat(),
        "status": session.status.value
    }


@router.get("/preview/{session_id}/info", dependencies=[Depends(require_auth)])
async def get_preview_info(session_id: str):
    """Get information about a preview session."""
    from app.services.preview_proxy_service import get_preview_proxy_service
    
    proxy_service = get_preview_proxy_service()
    session = await proxy_service.get_session(session_id)
    
    if not session:
        raise HTTPException(404, "Preview session not found")
    
    return session.to_dict()


@router.delete("/preview/{session_id}", dependencies=[Depends(require_auth)])
async def terminate_preview_session(session_id: str):
    """Terminate a preview session."""
    from app.services.preview_proxy_service import get_preview_proxy_service
    
    proxy_service = get_preview_proxy_service()
    success = await proxy_service.terminate_session(session_id)
    
    if not success:
        raise HTTPException(404, "Preview session not found")
    
    return {"status": "terminated"}


# ========================= VISUAL ARTIFACTS =========================

@router.get("/visual-artifacts/{project_id}", dependencies=[Depends(require_auth)])
async def get_visual_artifacts(project_id: str):
    """Get visual artifacts captured by Watcher agent."""
    from app.services.preview_proxy_service import get_preview_proxy_service
    
    proxy_service = get_preview_proxy_service()
    session = await proxy_service.get_session_by_project(project_id)
    
    if not session:
        return {
            "has_artifacts": False,
            "message": "No active preview session"
        }
    
    artifacts = await proxy_service.get_visual_artifacts(session.session_id)
    artifacts["has_artifacts"] = True
    return artifacts


@router.post("/visual-qa/{project_id}", dependencies=[Depends(require_auth)])
async def trigger_visual_qa(project_id: str):
    """Trigger Gemini Vision analysis on current preview."""
    from app.agents.watcher import WatcherAgent
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    
    e2b_service = get_e2b_vscode_service()
    sandbox_info = e2b_service.get_sandbox(project_id)
    
    if not sandbox_info:
        raise HTTPException(400, "No active sandbox. Execute project first.")
    
    preview_url = sandbox_info.get("preview_url")
    if not preview_url:
        raise HTTPException(400, "No preview URL available")
    
    watcher = WatcherAgent()
    
    artifacts = await watcher.capture_visual_artifacts(preview_url)
    context = {"project_id": project_id}
    analysis_result = await watcher.analyze_with_gemini_vision(artifacts, context)
    
    return {
        "artifacts": artifacts.to_dict(),
        "analysis": analysis_result
    }


# ========================= RELEASE AGENT =========================

@router.post("/release/{project_id}", dependencies=[Depends(require_auth)])
async def prepare_release(project_id: str, request: ReleaseRequest = None):
    """
    Prepare project for release with deployment artifacts.
    
    Generates:
    - Dockerfile or platform-specific config
    - CI/CD workflows
    - release.json manifest
    - README.md if missing
    """
    from app.agents.release import ReleaseAgent, DeployTarget
    
    project_path = BASE_PROJECTS_DIR / project_id
    if not project_path.exists():
        raise HTTPException(404, f"Project not found: {project_id}")
    
    blueprint = _load_blueprint(project_id)
    
    deploy_targets = None
    if request and request.deploy_targets:
        deploy_targets = []
        for target in request.deploy_targets:
            try:
                deploy_targets.append(DeployTarget(target.lower()))
            except ValueError:
                pass
    
    release_agent = ReleaseAgent()
    report = await release_agent.prepare_release(
        project_id=project_id,
        blueprint=blueprint,
        deploy_targets=deploy_targets,
        generate_readme=request.generate_readme if request else True,
        generate_cicd=request.generate_cicd if request else True
    )
    
    return report.to_dict()


@router.get("/release/{project_id}/download", dependencies=[Depends(require_auth)])
async def download_release(project_id: str):
    """Download project as ZIP archive with all generated artifacts."""
    from app.agents.release import ReleaseAgent
    
    project_path = BASE_PROJECTS_DIR / project_id
    if not project_path.exists():
        raise HTTPException(404, f"Project not found: {project_id}")
    
    release_agent = ReleaseAgent()
    archive_path = release_agent.create_archive(project_id)
    
    if not os.path.exists(archive_path):
        raise HTTPException(500, "Failed to create archive")
    
    return FileResponse(
        path=archive_path,
        media_type="application/zip",
        filename=f"{project_id}.zip"
    )
