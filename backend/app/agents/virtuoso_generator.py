# ACEA Sentinel - Virtuoso Generator
# Code generation: batch and sequential file generation from blueprints.
#
# Extracted from virtuoso.py to reduce god-file complexity.

import asyncio
import re
import json
import logging

from app.core.config import settings
from app.agents.virtuoso_normalizer import (
    normalize_file_paths,
    parse_json_robust,
    validate_cross_references,
    validate_required_files,
    sanitize_for_profile,
)

logger = logging.getLogger(__name__)


class VirtuosoGenerator:
    """Handles all code generation: batch, sequential, and blueprint-to-files."""

    def __init__(self):
        self.model = None

    async def generate_from_blueprint(self, blueprint: dict, existing_files: dict = None, errors: list = None) -> dict:
        """
        Generates complete file system based on blueprint.
        Uses batch generation to minimize API calls.

        TARGETED FIX MODE: When errors exist and existing_files are provided,
        routes through the repairer to only fix broken files instead
        of regenerating the entire project.
        """
        from app.core.socket_manager import SocketManager
        sm = SocketManager()

        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "Analyzing Blueprint..."})

        # TARGETED FIX MODE: delegate to repairer
        if errors and existing_files and len(existing_files) > 0:
            from app.agents.virtuoso_repairer import VirtuosoRepairer
            from app.agents.virtuoso_normalizer import extract_affected_files

            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🎯 Targeted fix mode: {len(errors)} errors to resolve (preserving {len(existing_files)} existing files)"})

            affected_files = extract_affected_files(errors, existing_files)

            repairer = VirtuosoRepairer()
            if affected_files:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🔧 Targeting {len(affected_files)} files: {affected_files[:5]}"})
                repaired = await repairer.repair_files_targeted(
                    current_files=existing_files,
                    affected_files=affected_files,
                    fix_suggestions=[str(e) for e in errors]
                )
                repaired = normalize_file_paths(repaired)
                return {"files": repaired, "signature": None}
            else:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "⚠️ Could not identify specific files. Using fuzzy repair..."})
                repaired = await repairer.repair_files(existing_files, errors)
                repaired = normalize_file_paths(repaired)
                return {"files": repaired, "signature": None}

        file_list = blueprint.get("file_structure", [])

        if not file_list:
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "Blueprint empty. Defaulting to main.py"})
            file_list = [{"path": "main.py", "description": "Main entry point script"}]

        prompt_context = f"Project: {blueprint.get('project_name')}\nStack: {blueprint.get('tech_stack', 'Auto-detect')}"
        if errors:
            prompt_context += f"\nFIX THESE ERRORS: {errors}"

        logger.info(f"Virtuoso: BATCH generating {len(file_list)} files...")
        await sm.emit("generation_started", {"total_files": len(file_list), "file_list": [f["path"] for f in file_list]})

        # BATCH: Generate all files in one call
        result = await self.batch_generate_files(file_list, prompt_context, existing_files)

        if isinstance(result, dict) and "files" in result:
            files = result["files"]
            signature = result.get("signature")
        else:
            files = result
            signature = None

        if blueprint.get("user_request"):
            files["prompt.txt"] = blueprint["user_request"]

        # Normalize all file paths
        files = normalize_file_paths(files)

        # POST-GENERATION SANITIZER
        from app.core.stack_profiles import detect_stack
        detected_stack = blueprint.get('tech_stack', 'Auto-detect')
        profile = detect_stack(blueprint.get('project_name', ''), detected_stack)
        files, removed = sanitize_for_profile(files, profile)
        if removed:
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🧹 Sanitizer removed {len(removed)} forbidden files: {removed}"})

        # Emit file generation events for UI
        for path, code in files.items():
            await sm.emit("file_generated", {"path": path, "content": code, "status": "created"})

        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"✅ Batch Complete: {len(files)} files created!"})

        return {"files": files, "signature": signature}

    async def batch_generate_files(self, file_list: list, context: str, existing_files: dict = None) -> dict:
        """
        Generate ALL files in ONE API call using hybrid client.
        Falls back to Ollama if Groq quota exhausted.
        Stack-agnostic: rules injected from StackProfile.
        """
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager
        from app.core.stack_profiles import detect_stack

        client = HybridModelClient(agent_name="virtuoso_generator")
        sm = SocketManager()

        # Detect stack profile from context for rule injection
        detected_stack = "auto"
        if "Stack:" in context:
            detected_stack = context.split("Stack:")[1].strip().split("\n")[0].strip()

        profile = detect_stack("", detected_stack)
        stack_rules = profile.get_virtuoso_rules_text()

        # Build file specification
        file_specs = "\n".join([
            f"FILE: {f['path']}\nDESCRIPTION: {f.get('description', '')}\n"
            for f in file_list
        ])

        prompt = f"""
You are The Virtuoso, an expert code generator.

CONTEXT: {context}

TASK: Generate ALL files for this project in ONE response.

FILES TO GENERATE:
{file_specs}

OUTPUT FORMAT (CRITICAL):
Return a valid JSON object where:
- Keys are file paths (strings)
- Values are complete file contents (strings)

Example:
{{
    "path/to/main.ext": "import ...\\\\n\\\\n// Complete implementation",
    "path/to/config.ext": "// Configuration file content"
}}

RULES:
1. NO markdown code blocks
2. Production-ready, complete code
3. Include all imports
4. Proper JSON escaping
5. INTELLIGENT DEPENDENCY MANAGEMENT:
   - Generate the appropriate dependency manifest for the stack ({profile.dependency_manifest or 'as needed'}).
   - Use a recent stable major version for all dependencies (e.g. "^18.0.0"). NEVER use "latest".
   - Do NOT assume any dependencies are pre-installed. You are the sole dependency manager.
6. STACK-SPECIFIC RULES ({profile.display_name}):
{stack_rules if stack_rules else "   No special rules for this stack."}
7. IMPORT PATH RULES (all frameworks):
   - Verify import paths match the EXACT file paths you generate.
   - Count directory levels carefully when using relative imports.
8. COMPULSORY: Include a "__thought_signature__" key (as the first key) with this structure:
   {{
     "intent": "Generating complete project files",
     "rationale": "Explain your tech stack and structure choices",
     "confidence": 0.9,
     "alternatives_considered": ["Alternative A", "Alternative B"],
     "context_used": ["Blueprint", "User Prompt"],
     "predicted_outcome": "Complete implementation"
   }}
9. Return ONLY the JSON object
"""

        max_attempts = 3
        last_response = None
        last_error = "No attempts made"

        for attempt in range(max_attempts):
            try:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"Batch generation (Attempt {attempt+1}/{max_attempts})..."})

                if attempt == 0 or last_response is None:
                    response = await client.generate(prompt, json_mode=True)
                else:
                    fix_prompt = f"""Your previous response was not valid JSON. 
The error was: {last_error}

Here is the broken response (first 2000 chars):
{last_response[:2000]}

Please return the SAME content but as VALID JSON. Rules:
- All string values must have properly escaped quotes (use \\\\")
- All string values must have properly escaped newlines (use \\\\n)
- No trailing commas before }} or ]]
- Return ONLY the JSON object, no markdown
"""
                    response = await client.generate(fix_prompt, json_mode=True)

                last_response = response

                # Try parsing with recovery pipeline
                files_dict, parse_error = parse_json_robust(response)

                if files_dict is not None:
                    # Extract Signature
                    signature = None
                    if "__thought_signature__" in files_dict:
                        sig_data = files_dict.pop("__thought_signature__")
                        from app.agents.state import ThoughtSignature
                        from datetime import datetime
                        import uuid

                        signature = ThoughtSignature(
                            signature_id=f"sig_virtuoso_{uuid.uuid4().hex[:8]}",
                            agent="VIRTUOSO",
                            step_id=None,
                            timestamp=datetime.now().isoformat(),
                            intent=sig_data.get("intent", "Code Generation") if isinstance(sig_data, dict) else "Code Generation",
                            rationale=sig_data.get("rationale", "") if isinstance(sig_data, dict) else "",
                            confidence=float(sig_data.get("confidence", 0.8)) if isinstance(sig_data, dict) else 0.8,
                            alternatives_considered=sig_data.get("alternatives_considered", []) if isinstance(sig_data, dict) else [],
                            context_used=sig_data.get("context_used", []) if isinstance(sig_data, dict) else [],
                            predicted_outcome=sig_data.get("predicted_outcome", "") if isinstance(sig_data, dict) else "",
                            token_usage=len(response) // 4,
                            model_used="moonshotai/kimi-k2-instruct-0905"
                        )

                    # VALIDATION: Check content of generated .json files
                    for path, content in list(files_dict.items()):
                        if path.endswith(".json") and isinstance(content, str):
                            try:
                                json.loads(content, strict=False)
                            except json.JSONDecodeError:
                                fixed_content = re.sub(r',\s*([}\]])', r'\1', content)
                                try:
                                    json.loads(fixed_content, strict=False)
                                    files_dict[path] = fixed_content
                                except Exception:
                                    files_dict[path] = "{}"

                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"✅ Generated {len(files_dict)} files in batch"})

                    # POST-GENERATION: Validate cross-references
                    files_dict = validate_cross_references(files_dict)
                    if len(files_dict) > len(file_list):
                        new_count = len(files_dict) - len(file_list)
                        if new_count > 0:
                            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  📎 Cross-ref validation: auto-created {new_count} missing referenced files"})

                    # POST-GENERATION: Validate required files
                    files_dict = validate_required_files(files_dict, profile)

                    return {"files": files_dict, "signature": signature}

                else:
                    last_error = parse_error
                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ JSON parse error: {str(parse_error)[:80]}"})
                    await asyncio.sleep(1)
                    continue

            except Exception as e:
                error_str = str(e)
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ Error: {error_str[:50]}..."})
                last_error = error_str

                if "Ollama not available" in error_str:
                    break

                await asyncio.sleep(1)
                continue

        # Fallback: Sequential generation
        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "⚠️ Batch failed. Using sequential generation..."})
        return await self.sequential_generate_files(file_list, context, existing_files)

    async def sequential_generate_files(self, file_list: list, context: str, existing_files: dict = None) -> dict:
        """Fallback: Generate files one at a time. Skips files that already exist."""
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_generator")
        sm = SocketManager()

        files = existing_files.copy() if existing_files else {}

        for file_info in file_list:
            path = file_info.get("path")
            desc = file_info.get("description")

            if path in files and files[path] and len(files[path].strip()) > 10:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⏩ Skipping {path} (already generated)"})
                continue

            await sm.emit("file_status", {"path": path, "status": "generating"})
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"Coding {path}..."})

            from app.core.stack_profiles import detect_stack
            seq_profile = detect_stack("", context.split("Stack:")[1].strip().split("\n")[0].strip() if "Stack:" in context else "auto")
            seq_rules = seq_profile.get_virtuoso_rules_text()

            prompt = f"""
Generate production code for: {path}
Description: {desc}
Context: {context}

Return ONLY the code, no markdown blocks.

RULES ({seq_profile.display_name}):
{seq_rules if seq_rules else "Write clean, production-ready code."}
"""

            try:
                code = await client.generate(prompt)
                code = code.replace("```python", "").replace("```typescript", "").replace("```javascript", "").replace("```js", "").replace("```ts", "")
                code = code.replace("```tsx", "").replace("```json", "").replace("```", "").strip()

                for lang in ["javascript", "typescript", "python", "json", "tsx", "jsx", "js", "ts"]:
                    if re.match(f"^{lang}\\s+", code, re.IGNORECASE):
                        code = re.sub(f"^{lang}\\s+", "", code, flags=re.IGNORECASE).strip()
                files[path] = code

                await sm.emit("file_generated", {"path": path, "content": code, "status": "created"})

            except Exception as e:
                files[path] = f"# Error generating {path}: {e}"

        return files
