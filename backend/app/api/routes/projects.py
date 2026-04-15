# Project filesystem, debug, documentation, and AI file edit endpoints

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import FileResponse
from datetime import datetime
import os

from app.core.auth import require_auth
from app.core.rate_limiter import limiter
from app.api.models import UpdateFileRequest, AIUpdateRequest
from app.api.helpers import _load_blueprint

from app.core.filesystem import (
    read_project_files,
    read_file,
    update_file_content,
    archive_project,
    BASE_PROJECTS_DIR
)

router = APIRouter()


# ========================= FILESYSTEM =========================

@router.get("/projects/{project_id}/files", dependencies=[Depends(require_auth)])
async def get_project_files(project_id: str):
    return read_project_files(project_id)


@router.get("/projects/{project_id}/files/content", dependencies=[Depends(require_auth)])
async def get_file_content(project_id: str, path: str):
    content = read_file(project_id, path)
    if content is None:
        raise HTTPException(404, "File not found")
    return {"content": content}


@router.put("/projects/{project_id}/files", dependencies=[Depends(require_auth)])
async def update_file(project_id: str, request: UpdateFileRequest):
    if not update_file_content(project_id, request.path, request.content):
        raise HTTPException(500, "Failed to update file")
    return {"status": "updated"}


@router.delete("/projects/{project_id}/files", dependencies=[Depends(require_auth)])
async def delete_file_endpoint(project_id: str, path: str):
    from app.core.filesystem import delete_file
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    
    if not delete_file(project_id, path):
        raise HTTPException(500, "Failed to delete file")
    
    e2b = get_e2b_vscode_service()
    await e2b.delete_file_in_sandbox(project_id, path)
    
    return {"status": "deleted"}


@router.get("/projects/{project_id}/download", dependencies=[Depends(require_auth)])
async def download_project(project_id: str):
    zip_path = archive_project(project_id)
    if not zip_path or not os.path.exists(zip_path):
        raise HTTPException(404, "Archive failed")
    return FileResponse(zip_path, media_type="application/zip", filename=f"{project_id}.zip")


# ========================= AI FILE EDIT =========================

@router.post("/update-file-ai/{project_id}", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def ai_update_file(request: Request, project_id: str, body: AIUpdateRequest):
    from app.services.smart_orchestrator import get_smart_orchestrator

    content = read_file(project_id, body.file_path)
    if content is None:
        raise HTTPException(404, "File not found")

    orchestrator = get_smart_orchestrator()
    updated = await orchestrator.update_single_file(
        project_id, body.file_path, content, body.instruction
    )

    update_file_content(project_id, body.file_path, updated)
    return {"status": "success"}


# ========================= DEBUG & DOCUMENTATION =========================

@router.post("/debug/{project_id}", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def debug_project(request: Request, project_id: str):
    """AI-powered debug analysis for a project."""
    from app.agents.tester import TesterAgent
    from pathlib import Path
    
    project_dir = BASE_PROJECTS_DIR / project_id
    if not project_dir.exists():
        raise HTTPException(404, f"Project not found: {project_id}")
    
    log_sources = []
    
    log_file = project_dir / "execution.log"
    if log_file.exists():
        log_sources.append(log_file.read_text(encoding="utf-8", errors="replace"))
    
    for log_name in ["npm-debug.log", "build.log", "error.log"]:
        lf = project_dir / log_name
        if lf.exists():
            log_sources.append(f"--- {log_name} ---\n{lf.read_text(encoding='utf-8', errors='replace')}")
    
    source_files = {}
    for ext in ["*.py", "*.js", "*.ts", "*.tsx", "*.jsx", "*.html", "*.css"]:
        for f in project_dir.rglob(ext):
            if "node_modules" not in str(f) and ".next" not in str(f):
                try:
                    rel = str(f.relative_to(project_dir))
                    source_files[rel] = f.read_text(encoding="utf-8", errors="replace")[:2000]
                except Exception:
                    pass
    
    combined_logs = "\n\n".join(log_sources) if log_sources else "No execution logs available."
    
    try:
        tester = TesterAgent()
        analysis = await tester.analyze_execution(
            logs=combined_logs,
            context={
                "project_id": project_id,
                "file_count": len(source_files),
                "files_summary": list(source_files.keys())[:20],
                "source_snippets": dict(list(source_files.items())[:5])
            }
        )
        
        return {
            "project_id": project_id,
            "status": "analyzed",
            "issues_found": analysis.get("issues", []),
            "suggestions": analysis.get("suggestions", []),
            "severity": analysis.get("severity", "info"),
            "quick_check": tester.quick_check(combined_logs) if hasattr(tester, 'quick_check') else None
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Debug analysis failed: {str(e)}")


@router.post("/generate-docs/{project_id}", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def generate_docs(request: Request, project_id: str):
    """Generate README.md documentation for a project."""
    from app.agents.documenter import DocumenterAgent
    from pathlib import Path
    
    project_dir = BASE_PROJECTS_DIR / project_id
    if not project_dir.exists():
        raise HTTPException(404, f"Project not found: {project_id}")
    
    blueprint = _load_blueprint(project_id)
    
    project_files = read_project_files(project_id)
    project_context = {
        "project_id": project_id,
        "file_list": sorted(project_files.keys()) if isinstance(project_files, dict) else [],
        "tech_stack": blueprint.get("tech_stack", "Unknown"),
        "project_type": blueprint.get("projectType", "frontend"),
        "project_name": blueprint.get("project_name", project_id),
    }
    
    try:
        documenter = DocumenterAgent()
        readme_content = await documenter.generate_readme(
            context=project_context,
            blueprint=blueprint
        )
        
        readme_path = project_dir / "README.md"
        readme_path.write_text(readme_content, encoding="utf-8")
        
        return {
            "status": "generated",
            "project_id": project_id,
            "file": "README.md",
            "content": readme_content,
            "message": "README.md generated successfully"
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Documentation generation failed: {str(e)}")
