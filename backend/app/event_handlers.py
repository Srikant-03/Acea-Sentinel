# Socket.IO Event Handlers
# Imports sio from socket_manager (no circular import)

import asyncio
import logging
from datetime import datetime
from app.core.socket_manager import sio

logger = logging.getLogger(__name__)


def _sanitize_error(e: Exception) -> str:
    """
    Return a user-safe error message.
    
    Internal details (module paths, stack frames, exception types)
    are logged server-side but never sent to WebSocket clients.
    """
    msg = str(e)
    # Strip common internal prefixes that leak module paths
    for prefix in ["app.", "backend.", "core.", "agents.", "services."]:
        msg = msg.replace(prefix, "")
    # Truncate and genericize if it looks like a traceback
    if "Traceback" in msg or "File \"" in msg or len(msg) > 200:
        return "An internal error occurred. Please check server logs for details."
    # Cap length
    return msg[:150]

@sio.event
async def connect(sid, environ):
    try:
        print(f"Client connected: {sid}")
    except Exception as e:
        print(f"Connect Error: {e}")

@sio.event
async def disconnect(sid):
    try:
        print(f"Client disconnected: {sid}")
    except Exception as e:
        print(f"Disconnect Error: {e}")


async def _stream_graph_events(sid, graph, initial_state, config, project_id):
    """
    Shared graph streaming logic used by both start_mission and resume_mission.
    
    Handles:
    - Streaming graph events with agent status updates
    - State snapshots for Time Travel
    - Metrics (latency, token estimates, cost)
    - Node-specific logging (architect, virtuoso, sentinel, watcher)
    - Mission completion and VS Code environment setup
    """
    start_time = datetime.now()
    
    async for event in graph.astream(initial_state, config=config):
        for node_name, state_update in event.items():
            agent_name = node_name.upper()
            await sio.emit('agent_status', {'agent_name': agent_name, 'status': 'working'}, room=sid)
            
            # Emit State Snapshot for Time Travel
            if "messages" in state_update:
                safe_state = {
                    "run_id": state_update.get("run_id"),
                    "current_status": node_name,
                    "iteration_count": state_update.get("iteration_count"),
                    "file_system": state_update.get("file_system", {}),
                    "retry_count": state_update.get("retry_count"),
                }
                await sio.emit('state_update', {'state': safe_state}, room=sid)

            # Emit Metrics
            current_time = datetime.now()
            duration = (current_time - start_time).total_seconds() * 1000
            estimated_tokens = len(str(state_update)) // 4
            estimated_cost = (estimated_tokens / 1_000_000) * 0.50
            await sio.emit('metrics', {
                'data': {
                    'steps': state_update.get("iteration_count", 0),
                    'latency': int(duration), 
                    'tokens': estimated_tokens,
                    'cost': round(estimated_cost, 6)
                }
            }, room=sid)

            # Node-specific logging
            if "messages" in state_update:
                last_msg = state_update["messages"][-1]
                await sio.emit('agent_log', {'agent_name': agent_name, 'message': str(last_msg)}, room=sid)
            
            if "blueprint" in state_update and node_name == "architect":
                bp = state_update["blueprint"]
                await sio.emit('agent_log', {'agent_name': agent_name, 'message': f"Blueprint Complete: {bp.get('project_name')}"}, room=sid)
                
            if "file_system" in state_update and node_name == "virtuoso":
                files = state_update["file_system"]
                await sio.emit('agent_log', {'agent_name': agent_name, 'message': f"Generated {len(files)} files."}, room=sid)
                
            if "security_report" in state_update and node_name == "sentinel":
                status = state_update["security_report"].get("status")
                await sio.emit('agent_log', {'agent_name': agent_name, 'message': f"Security Scan: {status}"}, room=sid)

            if "visual_report" in state_update and node_name == "watcher":
                report = state_update["visual_report"]
                status = report.get("status", "UNKNOWN")
                await sio.emit('agent_log', {'agent_name': agent_name, 'message': f"Visual Verification: {status}"}, room=sid)

            # Status: error or success
            if "error" in state_update:
                 await sio.emit('agent_status', {'agent_name': agent_name, 'status': 'error'}, room=sid)
            else:
                 await sio.emit('agent_status', {'agent_name': agent_name, 'status': 'success'}, room=sid)
            
            await asyncio.sleep(0.5) 

    # Mission complete
    await sio.emit('mission_complete', {'project_id': project_id}, room=sid)
    await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': 'Mission Sequence Concluded.'}, room=sid)


async def _setup_vscode_environment(sid, project_id):
    """
    Auto-create VS Code environment after mission completes.
    Extracted from start_mission to avoid duplication.
    """
    try:
        import os
        if not os.getenv("E2B_API_KEY"):
            await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': '⏩ VS Code setup skipped (E2B_API_KEY not configured)'}, room=sid)
            return
        
        await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': '🖥️ Setting up VS Code environment...'}, room=sid)
        
        from app.services.e2b_vscode_service import get_e2b_vscode_service
        from app.core.filesystem import BASE_PROJECTS_DIR
        import json
        from pathlib import Path
        
        # Load blueprint
        blueprint_path = BASE_PROJECTS_DIR / project_id / "blueprint.json"
        blueprint = {}
        if blueprint_path.exists():
            with open(blueprint_path) as f:
                blueprint = json.load(f)
        
        # Create VS Code environment
        vscode_service = get_e2b_vscode_service()
        
        async def progress_callback(msg):
            await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': msg}, room=sid)
        
        result = await vscode_service.create_vscode_environment(
            project_id,
            blueprint,
            on_progress=progress_callback
        )
        
        if result["status"] == "ready":
            await sio.emit('vscode_ready', {
                'project_id': project_id,
                'vscode_url': result['vscode_url'],
                'preview_url': result['preview_url'],
                'sandbox_id': result['sandbox_id'],
                'project_type': result.get('project_type', 'unknown'),
                'port': result.get('port', 3000)
            }, room=sid)
            await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': '✅ VS Code environment ready!'}, room=sid)
        else:
            await sio.emit('vscode_error', {
                'project_id': project_id,
                'error': result.get('message', 'Failed to create VS Code environment')
            }, room=sid)
            await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': f"⚠️ VS Code setup failed: {result.get('message', 'Unknown error')}"}, room=sid)
    except Exception as e:
        logger.error(f"VS Code setup error for {project_id}", exc_info=True)
        await sio.emit('vscode_error', {
            'project_id': project_id,
            'error': 'Failed to set up VS Code environment'
        }, room=sid)
        await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': '⚠️ VS Code setup encountered an error'}, room=sid)


def _enhance_prompt(prompt: str) -> str:
    """
    Enrich sparse user prompts for better project generation.
    Detailed prompts (>40 words or feature-rich) pass through unchanged.
    Short prompts (<15 words) get expanded with structure.
    Medium prompts get light UI/feature hints if missing.
    """
    if not prompt or not prompt.strip():
        return prompt
    
    clean = prompt.strip()
    word_count = len(clean.split())
    
    # Already detailed — don't touch
    if word_count > 40:
        return clean
    
    # Check for architectural signals that suggest a good prompt
    detail_signals = [
        "authentication", "auth", "login", "signup", "register",
        "database", "api", "endpoint", "route", "crud",
        "dashboard", "admin", "panel", "chart", "graph",
        "responsive", "dark mode", "theme", "animation",
        "payment", "stripe", "checkout", "cart",
        "search", "filter", "sort", "pagination",
        "upload", "download", "file", "image",
        "notification", "real-time", "websocket", "chat",
    ]
    
    has_details = sum(1 for s in detail_signals if s in clean.lower())
    
    # Already has enough detail signals
    if has_details >= 3:
        return clean
    
    # SHORT PROMPT: Expand with structure
    if word_count <= 15:
        core = clean
        for prefix in ["build ", "create ", "make ", "generate ", "design ", "i want ", "i need "]:
            if core.lower().startswith(prefix):
                core = core[len(prefix):]
                break
        
        if not core.lower().startswith(("a ", "an ", "the ")):
            core = f"a {core}"
        
        enhanced = (
            f"Build {core} with a clean, modern, responsive UI. "
            f"Include essential features, proper error handling, and intuitive navigation. "
            f"Use a professional color scheme and polished layout."
        )
        return enhanced
    
    # MEDIUM PROMPT: Add light UI hints if missing
    ui_words = ["ui", "design", "theme", "layout", "responsive", "dark", "modern", "clean", "styled"]
    if not any(w in clean.lower() for w in ui_words):
        clean += " Use a clean, modern, responsive UI with professional styling."
    
    return clean


@sio.event
async def start_mission(sid, data):
    """
    Triggered when user clicks 'INITIATE LAUNCH' in War Room.
    Data contains: {'prompt': 'Build a snake game...', 'tech_stack': 'React + Node.js'}
    """
    prompt = data.get('prompt')
    tech_stack = data.get('tech_stack', 'Auto-detect')
    print(f"Mission Start: {prompt} (Stack: {tech_stack})")
    
    # Enhance sparse prompts without over-engineering detailed ones
    enhanced_prompt = _enhance_prompt(prompt)
    if enhanced_prompt != prompt:
        await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': f'📝 Prompt enriched for better generation'}, room=sid)
        prompt = enhanced_prompt
    
    await sio.emit('agent_log', {'agent_name': 'SYSTEM', 'message': f'Mission Initiated: "{prompt[:60]}..."'}, room=sid)

    # Initialize Graph State
    initial_state = {
        "messages": [],
        "project_id": f"proj_{int(datetime.now().timestamp())}",
        "agent_id": f"proj_{int(datetime.now().timestamp())}",
        "run_id": sid,
        "user_prompt": prompt,
        "tech_stack": tech_stack,
        "iteration_count": 0,
        "max_iterations": 3,
        "current_status": "planning",
        "file_system": {},
        "errors": [],
        "retry_count": 0
    }
    
    project_id = initial_state['project_id']
    await sio.emit('mission_accepted', {'project_id': project_id}, room=sid)
    
    from app.core.orchestrator import graph
    config = {"configurable": {"thread_id": project_id}}
    
    try:
        await _stream_graph_events(sid, graph, initial_state, config, project_id)
        await _setup_vscode_environment(sid, project_id)
    except Exception as e:
        logger.error(f"Graph execution error for mission", exc_info=True)
        await sio.emit('mission_error', {'detail': _sanitize_error(e)}, room=sid)


@sio.event
async def resume_mission(sid, data):
    """
    Resume mission from checkpoint.
    Data: {'job_id': 'job_abc123'}
    """
    job_id = data.get('job_id')
    
    if not job_id:
        await sio.emit('mission_error', {'detail': 'job_id required'}, room=sid)
        return
    
    try:
        from app.core.orchestrator import resume_from_checkpoint, graph
        
        state = await resume_from_checkpoint(job_id)
        
        if not state:
            await sio.emit('mission_error', {
                'detail': f'No checkpoint found for {job_id}'
            }, room=sid)
            return
        
        await sio.emit('agent_log', {
            'agent_name': 'SYSTEM',
            'message': f'Resuming from checkpoint: {job_id}'
        }, room=sid)
        
        config = {"configurable": {"thread_id": job_id}}
        
        await _stream_graph_events(sid, graph, state, config, job_id)
        
        # Delete checkpoint on success
        from app.core.persistence import get_checkpoint_manager
        from app.core.config import settings
        manager = get_checkpoint_manager(settings.REDIS_URL)
        await manager.delete_checkpoint(job_id)
        
    except Exception as e:
        logger.error(f"Resume mission error for {job_id}", exc_info=True)
        await sio.emit('mission_error', {'detail': _sanitize_error(e)}, room=sid)


@sio.event
async def run_preview_browser_test(sid, data):
    """
    Triggered from the Preview panel "Browser Test" button.
    Data: {'project_id': '...', 'validation_level': 'standard'}
    """
    project_id = data.get('project_id')
    level = data.get('validation_level', 'standard')

    if not project_id:
        await sio.emit('preview_test_complete', {
            'overall_status': 'ERROR',
            'error': 'project_id is required',
        }, room=sid)
        return

    try:
        from app.services.preview_browser_test_service import get_preview_browser_test_service
        service = get_preview_browser_test_service()
        result = await service.run_test(project_id, level, sid=sid)
        await sio.emit('preview_test_complete', result, room=sid)
    except Exception as e:
        logger.error(f"Preview browser test error for {project_id}", exc_info=True)
        await sio.emit('preview_test_complete', {
            'overall_status': 'ERROR',
            'error': _sanitize_error(e),
        }, room=sid)


@sio.event
async def send_to_fix(sid, data):
    """
    Feed browser-test errors back into the self-healing loop.
    Data: {'project_id': '...', 'errors': [...]}
    """
    project_id = data.get('project_id')
    errors = data.get('errors', [])

    if not project_id or not errors:
        await sio.emit('agent_log', {
            'agent_name': 'SYSTEM',
            'message': '⚠️ send_to_fix requires project_id and errors'
        }, room=sid)
        return

    await sio.emit('agent_log', {
        'agent_name': 'SYSTEM',
        'message': f'🔄 Feeding {len(errors)} browser errors into self-healing pipeline…'
    }, room=sid)

    try:
        from app.core.orchestrator import graph, load_state

        # Load latest state for this project
        state = await load_state(project_id)
        if not state:
            # Build minimal state
            state = {
                "messages": [],
                "project_id": project_id,
                "agent_id": project_id,
                "run_id": sid,
                "user_prompt": "Fix browser errors",
                "tech_stack": "Auto-detect",
                "iteration_count": 0,
                "max_iterations": 3,
                "current_status": "fixing",
                "file_system": {},
                "errors": errors[:10],
                "retry_count": 0,
            }
        else:
            # Inject new errors and prompt into existing state
            fix_prompt = (
                f"Browser validation failed with {len(errors)} errors.\n"
                f"Please fix the following issues:\n"
                + "\n".join([f"- {e.get('message', str(e))}" for e in errors[:10]])
            )
            
            if isinstance(state, dict):
                state["errors"] = errors[:10]
                state["current_status"] = "fixing"
                state["messages"].append(fix_prompt)
                state["user_prompt"] = fix_prompt
            else:
                state.errors = errors[:10]
                state.current_status = "fixing"
                state.messages.append(fix_prompt)
                state.user_prompt = fix_prompt

        config = {"configurable": {"thread_id": project_id}}
        await _stream_graph_events(sid, graph, state, config, project_id)

    except Exception as e:
        logger.error(f"Send-to-fix error for {project_id}", exc_info=True)
        await sio.emit('mission_error', {'detail': _sanitize_error(e)}, room=sid)


@sio.event
async def clone_and_improve(sid, data):
    """
    Autonomous Repo Mode: clone any GitHub repo → analyze → improve → open PR.
    
    Data: {
        'repo_url': 'https://github.com/user/repo.git',
        'objective': 'Add dark mode support and improve accessibility',
        'branch': 'main'  (optional)
    }
    """
    repo_url = data.get('repo_url', '').strip()
    objective = data.get('objective', '').strip()
    branch = data.get('branch')

    if not repo_url or not objective:
        await sio.emit('mission_error', {
            'detail': 'repo_url and objective are required'
        }, room=sid)
        return

    project_id = f"repo_{int(datetime.now().timestamp())}"
    await sio.emit('mission_accepted', {'project_id': project_id}, room=sid)
    await sio.emit('agent_log', {
        'agent_name': 'SYSTEM',
        'message': f'🔬 Autonomous Repo Mode: {repo_url}'
    }, room=sid)

    try:
        # --- Step 1: Clone ---
        await sio.emit('agent_log', {
            'agent_name': 'GIT',
            'message': f'Cloning {repo_url}...'
        }, room=sid)
        await sio.emit('agent_status', {
            'agent_name': 'GIT', 'status': 'working'
        }, room=sid)

        from app.core.git_adapter import get_git_adapter
        git = get_git_adapter()
        success, msg, repo_path = git.clone_repository(project_id, repo_url, branch)

        if not success:
            await sio.emit('agent_log', {
                'agent_name': 'GIT',
                'message': f'❌ Clone failed: {msg}'
            }, room=sid)
            await sio.emit('mission_error', {'detail': msg}, room=sid)
            return

        await sio.emit('agent_log', {
            'agent_name': 'GIT',
            'message': f'✅ Cloned to {repo_path}'
        }, room=sid)

        # Create feature branch
        ok, branch_msg = git.create_feature_branch(project_id)
        if ok:
            await sio.emit('agent_log', {
                'agent_name': 'GIT',
                'message': f'🌿 {branch_msg}'
            }, room=sid)

        # --- Step 2: Analyze ---
        await sio.emit('agent_log', {
            'agent_name': 'ANALYZER',
            'message': 'Analyzing repository structure...'
        }, room=sid)
        await sio.emit('agent_status', {
            'agent_name': 'ANALYZER', 'status': 'working'
        }, room=sid)

        repo_analysis = git.analyze_repository(project_id)

        # Read files into file_system dict
        from pathlib import Path
        file_system = {}
        repo_dir = Path(repo_path)
        for f in repo_dir.rglob("*"):
            if f.is_file() and not git._should_ignore(f):
                rel = str(f.relative_to(repo_dir)).replace("\\", "/")
                try:
                    file_system[rel] = f.read_text(encoding='utf-8', errors='replace')
                except Exception:
                    pass

        await sio.emit('agent_log', {
            'agent_name': 'ANALYZER',
            'message': f'📊 {repo_analysis.get("total_files", 0)} files, '
                       f'{repo_analysis.get("total_lines", 0)} lines, '
                       f'languages: {list(repo_analysis.get("primary_languages", {}).keys())}'
        }, room=sid)
        await sio.emit('agent_status', {
            'agent_name': 'ANALYZER', 'status': 'success'
        }, room=sid)

        # --- Step 3: Plan ---
        await sio.emit('agent_log', {
            'agent_name': 'PLANNER',
            'message': 'Creating improvement plan...'
        }, room=sid)
        await sio.emit('agent_status', {
            'agent_name': 'PLANNER', 'status': 'working'
        }, room=sid)

        from app.agents.planner import get_planner_agent
        planner = get_planner_agent()
        context = {
            "repo_analysis": repo_analysis,
            "tech_stack": ", ".join(repo_analysis.get("primary_languages", {}).keys()),
            "file_system": file_system
        }
        plan, signature = await planner.create_plan(objective, context)

        await sio.emit('agent_log', {
            'agent_name': 'PLANNER',
            'message': f'✅ Plan: {len(plan.steps)} steps, ~{plan.estimated_duration_minutes}min'
        }, room=sid)
        await sio.emit('agent_status', {
            'agent_name': 'PLANNER', 'status': 'success'
        }, room=sid)
        await sio.emit('plan_generated', {
            'plan': plan.to_dict(),
            'steps': len(plan.steps),
            'estimated_duration': plan.estimated_duration_minutes
        }, room=sid)

        # --- Step 4: Run full pipeline ---
        await sio.emit('agent_log', {
            'agent_name': 'SYSTEM',
            'message': '🚀 Executing improvement pipeline...'
        }, room=sid)

        from app.core.orchestrator import graph

        # Detect tech stack from analysis
        languages = list(repo_analysis.get("primary_languages", {}).keys())
        tech_stack = languages[0] if languages else "Auto-detect"

        initial_state = {
            "messages": [],
            "project_id": project_id,
            "agent_id": project_id,
            "run_id": sid,
            "user_prompt": f"{objective}\n\nRepository: {repo_url}\n"
                          f"Current files and structure are provided.",
            "tech_stack": tech_stack,
            "iteration_count": 0,
            "max_iterations": 3,
            "current_status": "planning",
            "file_system": file_system,
            "errors": [],
            "retry_count": 0,
            "blueprint": {
                "project_name": repo_url.split("/")[-1].replace(".git", ""),
                "tech_stack": tech_stack,
                "projectType": "fullstack",
                "objective": objective,
                "repo_analysis": repo_analysis,
            },
            "repo_path": repo_path,
            "repo_url": repo_url,
            "execution_plan": plan,
        }

        config = {"configurable": {"thread_id": project_id}}
        await _stream_graph_events(sid, graph, initial_state, config, project_id)

        # --- Step 5: Commit improvements ---
        await sio.emit('agent_log', {
            'agent_name': 'GIT',
            'message': 'Committing improvements...'
        }, room=sid)

        ok, commit_msg, sha = git.commit_changes(
            project_id,
            f"feat: {objective[:50]} (ACEA autonomous)"
        )
        if ok and sha:
            await sio.emit('agent_log', {
                'agent_name': 'GIT',
                'message': f'✅ Committed: {sha} — {commit_msg}'
            }, room=sid)

        # Generate diff for artifact
        diff = git.get_diff(project_id)
        if diff:
            await sio.emit('agent_log', {
                'agent_name': 'GIT',
                'message': f'📝 Diff ready ({len(diff)} chars). '
                           'Use `git push` to open a PR.'
            }, room=sid)

        await sio.emit('mission_complete', {
            'project_id': project_id,
            'mode': 'autonomous_repo'
        }, room=sid)

    except Exception as e:
        logger.error(f"Clone-and-improve error for {repo_url}", exc_info=True)
        await sio.emit('mission_error', {'detail': _sanitize_error(e)}, room=sid)
