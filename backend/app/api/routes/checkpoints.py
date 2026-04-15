# Checkpoint, resume, thought signatures, artifacts, metrics, and strategy endpoints

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
import json

from app.core.auth import require_auth

router = APIRouter()


# ========================= CHECKPOINTS =========================

@router.get("/checkpoints", dependencies=[Depends(require_auth)])
async def list_checkpoints():
    """List all available checkpoints."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoints = await manager.list_checkpoints()
    
    return {
        "checkpoints": checkpoints,
        "count": len(checkpoints)
    }


@router.get("/checkpoints/{job_id}", dependencies=[Depends(require_auth)])
async def get_checkpoint(job_id: str):
    """Get checkpoint details."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoint = await manager.load_checkpoint(job_id)
    
    if not checkpoint:
        raise HTTPException(404, "Checkpoint not found")
    
    return {
        "job_id": job_id,
        "checkpoint": checkpoint
    }


@router.post("/resume/{job_id}", dependencies=[Depends(require_auth)])
async def resume_execution(job_id: str):
    """
    Resume execution from checkpoint using ResumeEngine.
    
    Workflow:
    1. Load and validate checkpoint via ResumeEngine
    2. Reconnect Git, rebuild StrategyEngine
    3. Determine correct graph entry node (mid-plan resumption)
    4. Launch pipeline asynchronously from the correct point
    """
    from app.core.resume_engine import get_resume_engine, ResumeValidationError
    import asyncio
    
    engine = get_resume_engine()
    
    try:
        state, entry_node = await engine.resume(job_id)
    except ResumeValidationError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Resume failed: {str(e)}")
    
    # Launch the resumed pipeline asynchronously
    async def _run_resumed_pipeline():
        try:
            from app.core.orchestrator import graph
            from app.core.socket_manager import SocketManager
            
            sm = SocketManager()
            await sm.emit("agent_log", {
                "agent_name": "SYSTEM",
                "message": f"🔄 Resuming job {job_id} from node '{entry_node}' "
                           f"(iteration {state.iteration_count}, "
                           f"retries {state.total_retries_used}/{state.max_total_retries})"
            })
            
            config = {"configurable": {"thread_id": job_id}}
            
            async for event in graph.astream(state, config=config):
                for node_name, state_update in event.items():
                    agent_name = node_name.upper()
                    await sm.emit("agent_status", {"agent_name": agent_name, "status": "working"})
                    if "messages" in state_update:
                        last_msg = state_update["messages"][-1]
                        await sm.emit("agent_log", {"agent_name": agent_name, "message": str(last_msg)})
                    await sm.emit("agent_status", {"agent_name": agent_name, "status": "success"})
            
            await sm.emit("mission_complete", {"project_id": state.project_id, "job_id": job_id})
            await sm.emit("agent_log", {"agent_name": "SYSTEM", "message": "🎉 Resumed pipeline complete"})
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            sm = SocketManager()
            await sm.emit("mission_error", {"detail": str(e), "job_id": job_id})
    
    asyncio.create_task(_run_resumed_pipeline())
    
    return {
        "job_id": job_id,
        "status": "resuming",
        "resume_entry_node": entry_node,
        "iteration": state.iteration_count,
        "retries_used": state.total_retries_used,
        "message": "Execution resumed. Connect via Socket.IO for updates.",
        "last_checkpoint": getattr(state, '_checkpoint_meta', {})
    }


@router.delete("/checkpoints/{job_id}", dependencies=[Depends(require_auth)])
async def delete_checkpoint(job_id: str):
    """Delete checkpoint after manual cancellation."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    success = await manager.delete_checkpoint(job_id)
    
    if not success:
        raise HTTPException(500, "Failed to delete checkpoint")
    
    return {"job_id": job_id, "status": "deleted"}


# ========================= THOUGHT SIGNATURES =========================

@router.get("/signatures/{project_id}", dependencies=[Depends(require_auth)])
async def get_signatures(project_id: str):
    """Get all thought signatures for a project."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoint = await manager.load_checkpoint(project_id)
    
    if not checkpoint:
        raise HTTPException(404, "Project not found")
    
    signatures = checkpoint.get("thought_signatures", [])
    
    return {
        "project_id": project_id,
        "signatures": signatures,
        "count": len(signatures),
        "agents": list(set(s.get("agent") for s in signatures))
    }


@router.get("/signatures/{project_id}/{signature_id}", dependencies=[Depends(require_auth)])
async def get_signature_detail(project_id: str, signature_id: str):
    """Get detailed view of single signature."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoint = await manager.load_checkpoint(project_id)
    
    if not checkpoint:
        raise HTTPException(404, "Project not found")
    
    signatures = checkpoint.get("thought_signatures", [])
    
    for sig in signatures:
        sig_id = sig.get("signature_id") if isinstance(sig, dict) else sig.signature_id
        if sig_id == signature_id:
            return sig
    
    raise HTTPException(404, "Signature not found")


# ========================= ARTIFACTS =========================

@router.get("/artifacts/{job_id}", dependencies=[Depends(require_auth)])
async def get_artifact_report(job_id: str):
    """Get complete artifact report for a job."""
    from pathlib import Path
    
    from app.core.artifact_generator import get_artifact_generator
    gen = get_artifact_generator()
    report_path = Path(gen.artifacts_dir) / job_id / "report.json"
    
    if not report_path.exists():
        raise HTTPException(404, "Artifact report not found")
    
    with open(report_path, encoding='utf-8') as f:
        report = json.load(f)
    
    return report


@router.get("/artifacts/{job_id}/download", dependencies=[Depends(require_auth)])
async def download_artifacts(job_id: str):
    """Download all artifacts as ZIP."""
    from pathlib import Path
    import zipfile
    import tempfile
    
    from app.core.artifact_generator import get_artifact_generator
    gen = get_artifact_generator()
    job_dir = Path(gen.artifacts_dir) / job_id
    
    if not job_dir.exists():
        raise HTTPException(404, "Artifacts not found")
    
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    zip_path = tmp.name
    tmp.close()
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file_path in job_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(job_dir)
                zipf.write(file_path, arcname)
    
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{job_id}_artifacts.zip"
    )


# ========================= METRICS & STRATEGY =========================

@router.get("/metrics/{job_id}", dependencies=[Depends(require_auth)])
async def get_job_metrics(job_id: str):
    """Returns MetricsCollector summary for the given job."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoint = await manager.load_checkpoint(job_id)
    
    if not checkpoint:
        raise HTTPException(404, "Job not found")
    
    metrics_data = checkpoint.get("metrics", {})
    
    try:
        from app.core.metrics_collector import get_metrics_collector
        mc = get_metrics_collector()
        live_summary = mc.summary()
        metrics_data = {**metrics_data, **live_summary}
    except Exception:
        pass
    
    return {
        "job_id": job_id,
        "metrics": metrics_data,
        "has_live_data": bool(metrics_data.get("timers"))
    }


@router.get("/strategy/{job_id}", dependencies=[Depends(require_auth)])
async def get_strategy_history(job_id: str):
    """Returns StrategyEngine attempt history for the given job."""
    from app.core.persistence import get_checkpoint_manager
    from app.core.config import settings
    
    manager = get_checkpoint_manager(settings.REDIS_URL)
    checkpoint = await manager.load_checkpoint(job_id)
    
    if not checkpoint:
        raise HTTPException(404, "Job not found")
    
    strategy_history = checkpoint.get("strategy_history", [])
    engine_state = checkpoint.get("strategy_engine_state", {})
    
    engine_summary = {}
    if engine_state:
        try:
            from app.core.strategy_engine import StrategyEngine
            engine = StrategyEngine.from_dict(engine_state)
            engine_summary = engine.get_summary()
        except Exception:
            pass
    
    return {
        "job_id": job_id,
        "strategy_history": strategy_history,
        "total_attempts": len(strategy_history),
        "retries_used": checkpoint.get("total_retries_used", 0),
        "max_retries": checkpoint.get("max_total_retries", 5),
        "engine_summary": engine_summary,
        "current_strategy": checkpoint.get("current_repair_strategy")
    }
