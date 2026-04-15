# Studio Mode (ACEA Sentinel desktop environment) endpoints

from fastapi import APIRouter, HTTPException, Depends

from app.core.auth import require_auth
from app.api.models import StudioModeRequest, StudioCommandRequest, StudioFileRequest

router = APIRouter()


@router.post("/studio/{project_id}", dependencies=[Depends(require_auth)])
async def activate_studio_mode(project_id: str, request: StudioModeRequest = None):
    """Activate Studio/Coder Mode with full desktop environment."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    from app.core.filesystem import read_project_files
    
    desktop_service = get_e2b_desktop_service()
    
    if not desktop_service.is_available():
        raise HTTPException(
            503,
            "Studio Mode not available. E2B Desktop SDK not installed."
        )
    
    files = read_project_files(project_id)
    if not files:
        raise HTTPException(404, "Project not found")
    
    # Convert file tree to flat dict
    file_dict = {}
    def flatten_files(node, path=""):
        if isinstance(node, dict):
            if "content" in node:
                file_dict[path] = node["content"]
            else:
                for key, value in node.items():
                    new_path = f"{path}/{key}" if path else key
                    flatten_files(value, new_path)
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, dict) and "path" in item:
                    flatten_files(item, item["path"])
    
    flatten_files(files)
    
    timeout = request.timeout_minutes if request else 60
    result = await desktop_service.create_desktop_environment(
        project_id=project_id,
        files=file_dict,
        timeout_minutes=timeout
    )
    
    if result["status"] == "error":
        raise HTTPException(500, result["message"])
    
    return result


@router.get("/studio/{project_id}", dependencies=[Depends(require_auth)])
async def get_studio_status(project_id: str):
    """Get status of Studio Mode session."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        return {"active": False}
    
    return {
        "active": True,
        "session": session.to_dict()
    }


@router.post("/studio/{project_id}/extend", dependencies=[Depends(require_auth)])
async def extend_studio_session(project_id: str, request: StudioModeRequest = None):
    """Extend Studio Mode session time."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    minutes = request.timeout_minutes if request else 30
    result = await desktop_service.extend_session(session.session_id, minutes)
    
    return result


@router.delete("/studio/{project_id}", dependencies=[Depends(require_auth)])
async def deactivate_studio_mode(project_id: str):
    """Deactivate Studio Mode and return to Preview Mode."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    success = await desktop_service.terminate_project_session(project_id)
    
    if not success:
        raise HTTPException(404, "No active Studio Mode session")
    
    return {"status": "deactivated", "mode": "preview"}


@router.post("/studio/{project_id}/sync", dependencies=[Depends(require_auth)])
async def sync_files_from_studio(project_id: str):
    """Sync files from Studio Mode sandbox back to backend."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    from app.core.filesystem import write_project_files
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        return {
            "status": "no_session",
            "files_count": 0,
            "files": []
        }
    
    files = await desktop_service.sync_files_from_desktop(session.session_id)
    
    if files:
        write_project_files(project_id, files)
    
    return {
        "status": "synced",
        "files_count": len(files),
        "files": list(files.keys())[:50]
    }


@router.post("/studio/{project_id}/command", dependencies=[Depends(require_auth)])
async def run_studio_command(project_id: str, request: StudioCommandRequest):
    """Run a command in the Studio Mode sandbox."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    result = await desktop_service.run_command(
        session.session_id,
        request.command,
        request.cwd or "/home/user/project",
        request.timeout
    )
    
    return result


@router.post("/studio/{project_id}/dev-server", dependencies=[Depends(require_auth)])
async def start_studio_dev_server(project_id: str, port: int = 3000):
    """Start development server in Studio Mode."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    result = await desktop_service.start_dev_server(session.session_id, port=port)
    return result


@router.get("/studio/{project_id}/files", dependencies=[Depends(require_auth)])
async def get_studio_files(project_id: str):
    """Get file tree from Studio Mode sandbox."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    tree = await desktop_service.get_file_tree(session.session_id)
    return tree


@router.get("/studio/{project_id}/file", dependencies=[Depends(require_auth)])
async def read_studio_file(project_id: str, path: str):
    """Read a file from Studio Mode sandbox."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    content = await desktop_service.read_file(session.session_id, path)
    
    if content is None:
        raise HTTPException(404, f"File not found: {path}")
    
    return {"path": path, "content": content}


@router.put("/studio/{project_id}/file", dependencies=[Depends(require_auth)])
async def write_studio_file(project_id: str, request: StudioFileRequest):
    """Write a file to Studio Mode sandbox."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    if request.content is None:
        raise HTTPException(400, "Content is required")
    
    success = await desktop_service.write_file(
        session.session_id,
        request.path,
        request.content
    )
    
    if not success:
        raise HTTPException(500, "Failed to write file")
    
    return {"status": "written", "path": request.path}


@router.post("/studio/{project_id}/heartbeat", dependencies=[Depends(require_auth)])
async def studio_heartbeat(project_id: str):
    """Record activity heartbeat to prevent idle suspension."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No active Studio Mode session")
    
    await desktop_service.record_activity(session.session_id)
    
    return {
        "status": "ok",
        "time_remaining_minutes": session.time_remaining_minutes(),
        "session_status": session.status.value
    }


@router.post("/studio/{project_id}/resume", dependencies=[Depends(require_auth)])
async def resume_studio_session(project_id: str):
    """Resume a suspended Studio Mode session."""
    from app.services.e2b_desktop_service import get_e2b_desktop_service
    
    desktop_service = get_e2b_desktop_service()
    session = await desktop_service.get_session_by_project(project_id)
    
    if not session:
        raise HTTPException(404, "No Studio Mode session to resume")
    
    result = await desktop_service.resume_session(session.session_id)
    
    if not result.get("success"):
        raise HTTPException(400, result.get("error", "Failed to resume"))
    
    return result
