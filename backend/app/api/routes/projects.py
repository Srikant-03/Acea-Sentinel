# Project filesystem, debug, documentation, AI file edit, history, deploy endpoints

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import FileResponse
from datetime import datetime
import os
import json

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


# ========================= PROJECT LISTING =========================

@router.get("/projects", dependencies=[Depends(require_auth)])
async def list_projects():
    """
    Browse all past projects with metadata.
    Returns project ID, creation date, file count, tech stack, and size.
    """
    projects = []
    
    if not BASE_PROJECTS_DIR.exists():
        return {"projects": [], "count": 0}
    
    for project_dir in sorted(BASE_PROJECTS_DIR.iterdir(), reverse=True):
        if not project_dir.is_dir():
            continue
        
        project_id = project_dir.name
        
        # Gather metadata
        file_count = sum(1 for f in project_dir.rglob("*") if f.is_file()
                        and "node_modules" not in str(f) and ".git" not in str(f))
        total_size = sum(f.stat().st_size for f in project_dir.rglob("*") if f.is_file()
                        and "node_modules" not in str(f) and ".git" not in str(f))
        created_at = datetime.fromtimestamp(project_dir.stat().st_ctime).isoformat()
        modified_at = datetime.fromtimestamp(project_dir.stat().st_mtime).isoformat()
        
        # Load blueprint if available
        blueprint = _load_blueprint(project_id)
        
        projects.append({
            "project_id": project_id,
            "name": blueprint.get("project_name", project_id) if blueprint else project_id,
            "tech_stack": blueprint.get("tech_stack", "Unknown") if blueprint else "Unknown",
            "created_at": created_at,
            "modified_at": modified_at,
            "file_count": file_count,
            "size_bytes": total_size,
            "size_mb": round(total_size / (1024 * 1024), 2),
            "has_blueprint": blueprint is not None,
        })
    
    return {"projects": projects, "count": len(projects)}


# ========================= SYSTEM METRICS =========================

@router.get("/system/metrics", dependencies=[Depends(require_auth)])
async def get_system_metrics():
    """Real-time system metrics: CPU, memory, disk, GPU (if available)."""
    from app.core.metrics_collector import MetricsCollector
    
    snapshot = MetricsCollector.system_snapshot()
    return {"system": snapshot, "collected_at": datetime.now().isoformat()}


# ========================= ONE-CLICK DEPLOY =========================

@router.post("/deploy/{project_id}", dependencies=[Depends(require_auth)])
async def deploy_project(project_id: str, request: Request):
    """
    One-click deploy to Vercel or Netlify.
    
    Body: { "target": "vercel" | "netlify", "token": "platform_api_token" }
    
    Flow:
    1. Prepare release (generate configs)
    2. Deploy via platform CLI/API
    """
    from app.agents.release import ReleaseAgent, DeployTarget
    import subprocess
    import tempfile
    
    body = await request.json()
    target = body.get("target", "vercel").lower()
    platform_token = body.get("token", "")
    
    project_path = BASE_PROJECTS_DIR / project_id
    if not project_path.exists():
        raise HTTPException(404, f"Project not found: {project_id}")
    
    # Step 1: Prepare release artifacts
    release_agent = ReleaseAgent()
    blueprint = _load_blueprint(project_id)
    
    try:
        deploy_target = DeployTarget(target)
    except ValueError:
        raise HTTPException(400, f"Unsupported target: {target}. Use 'vercel' or 'netlify'.")
    
    report = await release_agent.prepare_release(
        project_id=project_id,
        blueprint=blueprint,
        deploy_targets=[deploy_target],
        generate_readme=True,
        generate_cicd=False
    )
    
    # Step 2: Deploy
    if target == "vercel":
        return await _deploy_vercel(project_path, platform_token, project_id, report)
    elif target == "netlify":
        return await _deploy_netlify(project_path, platform_token, project_id, report)
    else:
        raise HTTPException(400, f"Deploy target '{target}' not yet supported")


async def _deploy_vercel(project_path, token, project_id, report):
    """Deploy to Vercel using CLI."""
    import subprocess
    
    env = os.environ.copy()
    if token:
        env["VERCEL_TOKEN"] = token
    
    try:
        # Try `vercel --yes --prod`
        result = subprocess.run(
            ["npx", "-y", "vercel", "--yes", "--prod", "--cwd", str(project_path)],
            capture_output=True, text=True, timeout=120, env=env
        )
        
        if result.returncode == 0:
            # Extract URL from output
            lines = result.stdout.strip().split("\n")
            deploy_url = lines[-1].strip() if lines else "unknown"
            
            return {
                "status": "deployed",
                "target": "vercel",
                "url": deploy_url,
                "project_id": project_id,
                "artifacts": report.generated_artifacts,
                "output": result.stdout[-500:]
            }
        else:
            return {
                "status": "failed",
                "target": "vercel",
                "error": result.stderr[-500:] or result.stdout[-500:],
                "project_id": project_id,
                "hint": "Ensure `vercel` CLI is installed and VERCEL_TOKEN is set."
            }
    except FileNotFoundError:
        return {
            "status": "failed",
            "target": "vercel",
            "error": "Vercel CLI not found. Install with: npm i -g vercel",
            "project_id": project_id
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "failed",
            "target": "vercel",
            "error": "Deploy timed out after 120 seconds",
            "project_id": project_id
        }


async def _deploy_netlify(project_path, token, project_id, report):
    """Deploy to Netlify using CLI."""
    import subprocess
    
    env = os.environ.copy()
    if token:
        env["NETLIFY_AUTH_TOKEN"] = token
    
    try:
        result = subprocess.run(
            ["npx", "-y", "netlify-cli", "deploy", "--prod", "--dir", str(project_path)],
            capture_output=True, text=True, timeout=120, env=env
        )
        
        if result.returncode == 0:
            # Extract URL from output
            import re
            url_match = re.search(r'https://[^\s]+\.netlify\.app[^\s]*', result.stdout)
            deploy_url = url_match.group(0) if url_match else "check Netlify dashboard"
            
            return {
                "status": "deployed",
                "target": "netlify",
                "url": deploy_url,
                "project_id": project_id,
                "artifacts": report.generated_artifacts,
                "output": result.stdout[-500:]
            }
        else:
            return {
                "status": "failed",
                "target": "netlify",
                "error": result.stderr[-500:] or result.stdout[-500:],
                "project_id": project_id,
                "hint": "Ensure NETLIFY_AUTH_TOKEN is set."
            }
    except FileNotFoundError:
        return {
            "status": "failed",
            "target": "netlify",
            "error": "Netlify CLI not found. Install with: npm i -g netlify-cli",
            "project_id": project_id
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "failed",
            "target": "netlify",
            "error": "Deploy timed out after 120 seconds",
            "project_id": project_id
        }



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
