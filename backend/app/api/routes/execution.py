# Execution (E2B) and testing endpoints

from fastapi import APIRouter, HTTPException, Depends, Request

from app.core.auth import require_auth
from app.core.rate_limiter import limiter
from app.api.models import TestGenerationRequest
from app.api.helpers import _load_blueprint, check_command

from app.core.filesystem import read_project_files, BASE_PROJECTS_DIR

router = APIRouter()


@router.post("/execute/{project_id}", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def execute_project(request: Request, project_id: str):
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    blueprint = _load_blueprint(project_id)
    e2b = get_e2b_vscode_service()
    return await e2b.create_vscode_environment(project_id, blueprint)


@router.get("/logs/{project_id}", dependencies=[Depends(require_auth)])
async def get_logs(project_id: str):
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    e2b = get_e2b_vscode_service()
    return {"logs": await e2b.get_logs(project_id)}


@router.post("/stop/{project_id}", dependencies=[Depends(require_auth)])
async def stop_project(project_id: str):
    from app.services.e2b_vscode_service import get_e2b_vscode_service
    e2b = get_e2b_vscode_service()
    return await e2b.stop_sandbox(project_id)


@router.post("/vscode/stop/{project_id}", dependencies=[Depends(require_auth)])
async def stop_vscode_project(project_id: str):
    """Alias for stop_project to match frontend expectation."""
    return await stop_project(project_id)


@router.post("/test/{project_id}", dependencies=[Depends(require_auth)])
async def test_project(project_id: str, request: TestGenerationRequest):
    from app.agents.testing_agent import TestingAgent

    if not check_command("pytest --version"):
        raise HTTPException(500, "pytest not installed on server")

    files = read_project_files(project_id)
    if not files:
        raise HTTPException(404, "Project not found")

    project_path = str(BASE_PROJECTS_DIR / project_id)
    agent = TestingAgent()

    if request.run_tests:
        return await agent.generate_and_run_tests(
            project_path=project_path,
            file_system=files,
            tech_stack=request.tech_stack
        )
    else:
        return await agent.quick_validate(project_path)
