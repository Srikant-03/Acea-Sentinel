# Shared helper functions for ACEA API endpoints.
# Extracted from endpoints.py to support sub-router modularity.

import json
import subprocess
import logging

from app.core.sandbox_guard import check_command_allowed
from app.core.filesystem import BASE_PROJECTS_DIR


logger = logging.getLogger(__name__)


def _load_blueprint(project_id: str) -> dict:
    """Load blueprint.json for the given project, or return defaults."""
    path = BASE_PROJECTS_DIR / project_id / "blueprint.json"
    if path.exists():
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            pass
    return {"tech_stack": "Unknown", "projectType": "frontend"}


def check_command(cmd: str) -> bool:
    """Check if a command exists, validated through SandboxGuard."""
    try:
        allowed, reason = check_command_allowed(cmd)
        if not allowed:
            logger.warning(f"check_command blocked: {cmd} — {reason}")
            return False
        subprocess.run(cmd.split(), capture_output=True, timeout=2)
        return True
    except Exception:
        return False
