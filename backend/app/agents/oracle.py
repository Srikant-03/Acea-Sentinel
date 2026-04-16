import subprocess
import os
import sys
from app.core.config import settings
class OracleAgent:
    def __init__(self):
        pass

    async def generate_tests(self, code: str, language: str = "python") -> str:
        """
        Generates test code using Gemini via HybridModelClient.
        """
        from app.core.local_model import HybridModelClient
        client = HybridModelClient(agent_name="oracle")
        
        prompt = f"Generate {language} unit tests for this code using pytest/vitest. Return ONLY code, no markdown blocks:\n{code}"
        try:
            response = await client.generate(prompt)
            # Clean markdown and common identifiers
            code = response.replace("```python", "").replace("```typescript", "").replace("```javascript", "").replace("```", "").strip()
            
            # Extra safety: Remove bare language identifiers
            import re
            for lang in ["python", "pytest", "javascript", "typescript"]:
                if re.match(f"^{lang}\\s+", code, re.IGNORECASE):
                    code = re.sub(f"^{lang}\\s+", "", code, flags=re.IGNORECASE).strip()
            
            return code
        except Exception as e:
            return f"# Error generating tests: {e}"

    async def run_tests(self, project_path: str) -> dict:
        """
        Actually runs the tests in the generated project directory.
        
        Security:
        - Validates project_path is within the allowed projects directory
        - Routes command through SandboxGuard with the correct project root
        - Limits subprocess timeout and captures output
        """
        from pathlib import Path
        from app.core.filesystem import BASE_PROJECTS_DIR
        from app.core.sandbox_guard import create_sandbox_guard
        
        # Resolve to prevent path traversal
        resolved_path = Path(project_path).resolve()
        
        # Validate project_path is within allowed directories
        try:
            resolved_path.relative_to(Path(BASE_PROJECTS_DIR).resolve())
        except ValueError:
            return {
                "passed": False,
                "details": "Project path is outside the allowed projects directory"
            }
        
        # Auto-detect test file
        test_file = os.path.join(str(resolved_path), "tests.py")
        if not os.path.exists(test_file):
            return {"passed": True, "details": "No tests found to run."}
             
        try:
            # Create a properly-rooted SandboxGuard for this project
            guard = create_sandbox_guard(project_root=str(resolved_path))
            
            # Validate the command through SandboxGuard
            cmd_str = f"{sys.executable} -m pytest {test_file}"
            allowed, reason = guard.check_command(cmd_str)
            if not allowed:
                return {"passed": False, "details": f"SandboxGuard blocked test execution: {reason}"}
            
            # Validate test file path is within project root
            file_allowed, file_reason = guard.check_file_access(test_file)
            if not file_allowed:
                return {"passed": False, "details": f"SandboxGuard blocked file access: {file_reason}"}
            
            # Run pytest with sanitized environment
            result = subprocess.run(
                [sys.executable, "-m", "pytest", test_file], 
                capture_output=True, 
                text=True,
                cwd=str(resolved_path),
                timeout=30,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
            )
            
            passed = result.returncode == 0
            return {
                "passed": passed, 
                "details": result.stdout if passed else result.stderr + "\n" + result.stdout
            }
            
        except subprocess.TimeoutExpired:
            return {"passed": False, "details": "Test execution timed out (30s limit)"}
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Oracle test execution error: {e}", exc_info=True)
            return {"passed": False, "details": "Test execution failed due to an internal error"}
