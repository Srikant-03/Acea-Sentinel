# Core agent endpoints + autonomous execution

from fastapi import APIRouter, HTTPException, Depends, Request
import asyncio
import uuid

from app.core.auth import require_auth
from app.core.rate_limiter import limiter
from app.api.models import PromptRequest, CodeGenRequest, AuditRequest, AutonomousRequest, GenerateRequest

from app.agents.architect import ArchitectAgent
from app.agents.virtuoso import VirtuosoAgent
from app.agents.sentinel import SentinelAgent

router = APIRouter()


@router.post("/architect/design", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def run_architect(request: Request, body: PromptRequest):
    agent = ArchitectAgent()
    result = await agent.design_system(body.prompt)
    return result


@router.post("/virtuoso/generate", dependencies=[Depends(require_auth)])
@limiter.limit("10/hour")
async def run_virtuoso(request: Request, body: CodeGenRequest):
    agent = VirtuosoAgent()
    code = await agent.generate_code(body.file_path, body.description)
    return {"code": code}


@router.post("/sentinel/audit", dependencies=[Depends(require_auth)])
@limiter.limit("20/hour")
async def run_sentinel(request: Request, body: AuditRequest):
    agent = SentinelAgent()
    return await agent.audit_code(body.file_path, body.code)


@router.post("/autonomous/execute", dependencies=[Depends(require_auth)])
@limiter.limit("5/hour")
async def autonomous_execute(request: Request, body: AutonomousRequest):
    """
    Main entry point for autonomous execution on existing repositories.
    
    Workflow:
    1. Clone repository
    2. Analyze codebase
    3. Create feature branch
    4. Generate plan
    5. Execute plan with self-healing
    6. Commit changes
    7. Generate report
    
    Returns job_id for tracking via Socket.IO
    """
    from app.core.git_adapter import get_git_adapter
    from app.agents.analyzer import get_analyzer_agent
    
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    
    try:
        # 1. Clone repository
        git_adapter = get_git_adapter()
        success, message, repo_path = git_adapter.clone_repository(
            project_id=job_id,
            repo_url=body.repo_url,
            branch=body.branch
        )
        
        if not success:
            raise HTTPException(500, f"Failed to clone repository: {message}")
        
        # 2. Create feature branch
        success, message = git_adapter.create_feature_branch(job_id)
        if not success:
            raise HTTPException(500, f"Failed to create branch: {message}")
        
        # 3. Analyze repository
        analyzer = get_analyzer_agent()
        analysis = await analyzer.analyze_codebase(repo_path, body.objective)
        
        # 4-7. Launch the full LangGraph pipeline asynchronously
        async def _run_autonomous_pipeline(job_id: str, repo_path: str, analysis: dict, request_data: dict):
            """Background task that runs the full LangGraph orchestration pipeline."""
            try:
                from app.core.orchestrator import graph
                from app.core.socket_manager import SocketManager
                
                sm = SocketManager()
                await sm.emit("agent_log", {
                    "agent_name": "SYSTEM",
                    "message": f"🚀 Starting autonomous pipeline for {request_data['repo_url']}"
                })
                
                initial_state = {
                    "messages": [],
                    "project_id": job_id,
                    "agent_id": job_id,
                    "run_id": job_id,
                    "user_prompt": request_data["objective"],
                    "tech_stack": request_data.get("tech_stack", "Auto-detect"),
                    "iteration_count": 0,
                    "max_iterations": request_data.get("max_iterations", 3),
                    "current_status": "planning",
                    "file_system": {},
                    "errors": [],
                    "retry_count": 0,
                    "repo_url": request_data["repo_url"],
                    "repo_path": repo_path,
                    "feature_branch": f"acea/{job_id}",
                    "analysis": analysis,
                }
                
                config = {"configurable": {"thread_id": job_id}}
                
                async for event in graph.astream(initial_state, config=config):
                    for node_name, state_update in event.items():
                        agent_name = node_name.upper()
                        await sm.emit("agent_status", {"agent_name": agent_name, "status": "working"})
                        if "messages" in state_update:
                            last_msg = state_update["messages"][-1]
                            await sm.emit("agent_log", {"agent_name": agent_name, "message": str(last_msg)})
                        await sm.emit("agent_status", {"agent_name": agent_name, "status": "success"})
                
                # 6. Commit changes if git adapter available
                try:
                    from app.core.git_adapter import get_git_adapter
                    git = get_git_adapter()
                    git.commit_changes(job_id, f"ACEA: {request_data['objective'][:60]}")
                    await sm.emit("agent_log", {"agent_name": "SYSTEM", "message": "✅ Changes committed to feature branch"})
                except Exception as commit_err:
                    await sm.emit("agent_log", {"agent_name": "SYSTEM", "message": f"⚠️ Commit skipped: {commit_err}"})
                
                # 7. Signal completion
                await sm.emit("mission_complete", {"project_id": job_id, "job_id": job_id})
                await sm.emit("agent_log", {"agent_name": "SYSTEM", "message": "🎉 Autonomous pipeline complete"})
                
            except Exception as e:
                import traceback
                traceback.print_exc()
                sm = SocketManager()
                await sm.emit("mission_error", {"detail": str(e), "job_id": job_id})
        
        # Fire-and-forget: launch pipeline in background
        asyncio.create_task(_run_autonomous_pipeline(
            job_id, repo_path, analysis,
            {
                "repo_url": body.repo_url,
                "objective": body.objective,
                "tech_stack": body.tech_stack,
                "max_iterations": body.max_iterations,
            }
        ))
        
        return {
            "job_id": job_id,
            "status": "executing",
            "repository": body.repo_url,
            "objective": body.objective,
            "analysis": analysis,
            "message": "Autonomous pipeline launched. Track progress via Socket.IO events."
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Autonomous execution failed: {str(e)}")
