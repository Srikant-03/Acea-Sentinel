# ACEA Sentinel - Virtuoso Repairer
# All repair strategies: targeted fix, full rewrite, add dependencies,
# fix configuration, cascade detection.
#
# Extracted from virtuoso.py to reduce god-file complexity.

import re
import json
import logging

from app.core.config import settings
from app.agents.virtuoso_normalizer import server_config_candidates

logger = logging.getLogger(__name__)


class VirtuosoRepairer:
    """Handles all self-healing repair strategies for generated code."""

    def __init__(self):
        pass

    async def repair_files(self, existing_files: dict, errors: list) -> dict:
        """
        SMART REPAIR: Fixes files based on error list or structured fix plans.
        """
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_repairer")
        sm = SocketManager()

        files_to_fix = {}  # path -> instruction

        # 1. Parse Errors/Fixes
        for item in errors:
            # Case A: Structured Fix (from TesterAgent)
            if isinstance(item, dict) and "file" in item and "change" in item:
                path = item["file"]
                instruction = item["change"]
                if path.startswith("/"): path = path[1:]
                files_to_fix[path] = instruction

            # Case B: String Error (Legacy/Raw)
            elif isinstance(item, str):
                match = re.search(r"FILE:\s*([^\s]+)\s*-\s*(.*)", item, re.IGNORECASE)
                if match:
                    path = match.group(1).strip()
                    instruction = match.group(2).strip()

                    if path.startswith("/"):
                        url_path = path.lstrip("/")
                        candidates = [
                            f"frontend/public/{url_path}",
                            f"frontend/src/{url_path}",
                            f"frontend/{url_path}",
                            f"frontend/views/{url_path}",
                            url_path,
                        ]
                        found = False
                        for candidate in candidates:
                            if candidate in existing_files:
                                files_to_fix[candidate] = instruction
                                found = True
                                break
                        if not found:
                            for server_file in server_config_candidates(existing_files):
                                existing_instruction = files_to_fix.get(server_file, "")
                                combined = f"{existing_instruction}; Also fix: {url_path} returns 404" if existing_instruction else f"Fix routing: {url_path} returns 404. Check static file serving path and ensure files are served from the correct directory."
                                files_to_fix[server_file] = combined
                                break
                    else:
                        if path.startswith("./"):
                            path = path[2:]
                        files_to_fix[path] = instruction
                else:
                    matched = False
                    for existing_path in existing_files.keys():
                        if existing_path in item or existing_path.split("/")[-1] in item:
                            files_to_fix[existing_path] = f"Fix error: {item}"
                            matched = True

                    if not matched and ("404" in item or "Not Found" in item):
                        for server_file in server_config_candidates(existing_files):
                            existing_instruction = files_to_fix.get(server_file, "")
                            combined = f"{existing_instruction}; {item}" if existing_instruction else f"Fix routing issue: {item}"
                            files_to_fix[server_file] = combined
                            break

        if not files_to_fix:
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "⚠️ Could not identify specific files to fix. Targeting server config files..."})
            for pf in server_config_candidates(existing_files, include_package=True):
                files_to_fix[pf] = f"Fix errors: {'; '.join(str(e)[:100] for e in errors[:5])}"
            if not files_to_fix:
                from app.agents.virtuoso_generator import VirtuosoGenerator
                generator = VirtuosoGenerator()
                return await generator.sequential_generate_files([{"path": p} for p in existing_files], f"Fix errors: {errors}")

        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🔧 Patching {len(files_to_fix)} files: {list(files_to_fix.keys())}"})

        repaired_files = existing_files.copy()
        changed_files = []

        for path, instruction in files_to_fix.items():
            original_code = existing_files.get(path, "")

            from app.core.stack_profiles import detect_stack
            repair_profile = detect_stack("", "auto")
            repair_rules = repair_profile.get_virtuoso_rules_text()

            prompt = f"""
SURGICAL FIX — Return ONLY the specific changes needed.

TARGET FILE: {path}
ERROR TO FIX: {instruction}

CURRENT CODE:
```
{original_code}
```

YOUR TASK:
Identify the EXACT lines causing the error and provide ONLY the fix.
Return your fix as SEARCH/REPLACE blocks. Each block finds exact text in the file 
and replaces it with the corrected version.

FORMAT (use this EXACTLY):
<<<<<<< SEARCH
exact lines to find in the current code
=======
replacement lines
>>>>>>> REPLACE

RULES:
1. The SEARCH section MUST match the current code EXACTLY (including whitespace/indentation).
2. Keep changes MINIMAL — fix ONLY what's broken. Do NOT rewrite unrelated code.
3. You may provide MULTIPLE SEARCH/REPLACE blocks if the fix requires changes in multiple places.
4. If the entire file needs restructuring (e.g., wrong static path), you may provide a larger block.
5. Preserve all existing functionality that is not related to the error.
{repair_rules if repair_rules else ''}
"""
            try:
                patch_response = await client.generate(prompt)
                patch_response = patch_response.replace("```diff", "").replace("```", "").strip()

                patched_code = self._apply_patches(original_code, patch_response, path)

                if patched_code != original_code:
                    repaired_files[path] = patched_code
                    changed_files.append(path)
                    await sm.emit("file_generated", {"path": path, "content": patched_code, "status": "patched"})
                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  ✅ Patched {path}"})
                else:
                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  ⚠️ Patch didn't apply for {path}, using full fix..."})
                    full_code = await self._full_fix_single_file(client, path, original_code, instruction, repair_rules)
                    if full_code and full_code != original_code:
                        repaired_files[path] = full_code
                        changed_files.append(path)
                        await sm.emit("file_generated", {"path": path, "content": full_code, "status": "repaired"})

                # Validate JSON immediately if fixing a JSON file
                if path.endswith(".json") and path in repaired_files:
                    try:
                        json.loads(repaired_files[path], strict=False)
                    except json.JSONDecodeError:
                        try:
                            match = re.search(r"(\{.*\})", repaired_files[path], re.DOTALL)
                            if match:
                                san_code = match.group(1)
                                json.loads(san_code, strict=False)
                                repaired_files[path] = san_code
                            else:
                                raise ValueError("Generated code is not valid JSON")
                        except Exception:
                            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ Generated invalid JSON for {path}. Keeping original."})
                            repaired_files[path] = original_code
                            if path in changed_files:
                                changed_files.remove(path)

            except Exception as e:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"Failed to patch {path}: {e}"})

        # --- CASCADE DETECTION ---
        if changed_files:
            cascade_files = self._find_cascade_files(changed_files, repaired_files)
            if cascade_files:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🔗 Cascade: {len(cascade_files)} dependent files may need updates: {cascade_files}"})
                for cascade_path in cascade_files:
                    if cascade_path in repaired_files and cascade_path not in changed_files:
                        try:
                            cascade_code = await self._fix_cascade_file(
                                client, cascade_path, repaired_files[cascade_path],
                                changed_files, repaired_files
                            )
                            if cascade_code and cascade_code != repaired_files[cascade_path]:
                                repaired_files[cascade_path] = cascade_code
                                await sm.emit("file_generated", {"path": cascade_path, "content": cascade_code, "status": "cascade_fix"})
                                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  🔗 Cascade-fixed {cascade_path}"})
                        except Exception as cas_err:
                            logger.warning(f"Cascade fix failed for {cascade_path}: {cas_err}")

        return repaired_files

    def _apply_patches(self, original: str, patch_text: str, filepath: str) -> str:
        """
        Apply SEARCH/REPLACE patch blocks to the original code.
        Returns the patched code, or the original if no patches matched.
        """
        blocks = re.findall(
            r'<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE',
            patch_text,
            re.DOTALL
        )

        if not blocks:
            blocks = re.findall(
                r'<<<+\s*SEARCH\s*\n(.*?)\n===+\n(.*?)\n>>>+\s*REPLACE',
                patch_text,
                re.DOTALL
            )

        if not blocks:
            logger.debug(f"No SEARCH/REPLACE blocks found in patch for {filepath}")
            return original

        result = original
        applied = 0

        for search, replace in blocks:
            search = search.strip('\r')
            replace = replace.strip('\r')

            if search in result:
                result = result.replace(search, replace, 1)
                applied += 1
            else:
                search_stripped = '\n'.join(line.rstrip() for line in search.split('\n'))
                result_stripped = '\n'.join(line.rstrip() for line in result.split('\n'))
                if search_stripped in result_stripped:
                    result = result_stripped.replace(search_stripped, replace, 1)
                    applied += 1
                else:
                    logger.debug(f"Patch block didn't match for {filepath}: {search[:80]}...")

        if applied > 0:
            logger.info(f"Applied {applied}/{len(blocks)} patch blocks to {filepath}")
            return result

        return original

    async def _full_fix_single_file(self, client, path: str, original_code: str, instruction: str, repair_rules: str) -> str:
        """
        Fallback: Full file regeneration for a single file when surgical patching fails.
        """
        prompt = f"""
FIX THIS FILE. Return the COMPLETE fixed code.

TARGET: {path}
ERROR: {instruction}

CURRENT CODE:
{original_code}

TASK: Fix the error while keeping all existing functionality intact.
Return ONLY the fixed code, no explanations.
{repair_rules if repair_rules else ''}
"""
        new_code = await client.generate(prompt)
        new_code = new_code.replace("```python", "").replace("```typescript", "").replace("```javascript", "").replace("```js", "").replace("```ts", "")
        new_code = new_code.replace("```tsx", "").replace("```json", "").replace("```", "").strip()

        for lang in ["javascript", "typescript", "python", "json", "tsx", "jsx", "js", "ts"]:
            if re.match(f"^{lang}\\s+", new_code, re.IGNORECASE):
                new_code = re.sub(f"^{lang}\\s+", "", new_code, flags=re.IGNORECASE).strip()

        return new_code

    def _find_cascade_files(self, changed_files: list, all_files: dict) -> list:
        """
        Find files that depend on the changed files and may need updates.
        """
        cascade = []

        changed_basenames = {}
        for cf in changed_files:
            basename = cf.split("/")[-1]
            name_no_ext = basename.rsplit(".", 1)[0] if "." in basename else basename
            changed_basenames[basename] = cf
            changed_basenames[name_no_ext] = cf

        for path, content in all_files.items():
            if path in changed_files:
                continue

            for ref_name, changed_path in changed_basenames.items():
                patterns = [
                    f"require('{ref_name}",
                    f'require("{ref_name}',
                    f"from '{ref_name}",
                    f'from "{ref_name}',
                    f"import '{ref_name}",
                    f'import "{ref_name}',
                    f'src="{ref_name}',
                    f"src='{ref_name}",
                    f'href="{ref_name}',
                    f"href='{ref_name}",
                    f"/{ref_name}",
                ]
                if any(p in content for p in patterns):
                    cascade.append(path)
                    break

        return cascade[:5]

    async def _fix_cascade_file(self, client, path: str, content: str, changed_files: list, all_files: dict) -> str:
        """
        Fix a file that depends on changed files. Only apply necessary updates.
        """
        changes_summary = []
        for cf in changed_files:
            new_content = all_files.get(cf, "")
            changes_summary.append(f"CHANGED FILE: {cf}\nNEW CONTENT (first 500 chars):\n{new_content[:500]}")

        prompt = f"""
CASCADE FIX — A dependency of this file was modified. Check if this file needs updates.

THIS FILE: {path}
```
{content}
```

THE FOLLOWING FILES WERE JUST FIXED:
{chr(10).join(changes_summary)}

YOUR TASK:
1. Check if {path} needs any changes due to the fixes above (e.g., updated paths, changed exports, renamed functions).
2. If YES, return SEARCH/REPLACE blocks with ONLY the specific changes.
3. If NO changes needed, return exactly: NO_CHANGES_NEEDED

FORMAT for changes:
<<<<<<< SEARCH
exact lines to find
=======
replacement lines
>>>>>>> REPLACE
"""
        response = await client.generate(prompt)
        response = response.strip()

        if "NO_CHANGES_NEEDED" in response:
            return content

        patched = self._apply_patches(content, response, path)
        return patched

    # --- Strategy-Specific Repair Methods ---

    async def repair_files_targeted(
        self,
        current_files: dict,
        affected_files: list,
        fix_suggestions: list
    ) -> dict:
        """
        Perform targeted surgical fixes on specific files.
        Uses SEARCH/REPLACE patches, not full file regeneration.
        """
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_repairer")
        sm = SocketManager()

        fixes_prompt = "\n".join(f"- {s}" for s in fix_suggestions)

        if not affected_files and not fix_suggestions:
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "⚠️ No affected files or suggestions. Nothing to fix."})
            return current_files

        # --- RESOLVE affected_files ---
        resolved_files = []
        missing_asset_instructions = {}

        for af in affected_files[:8]:
            if af in current_files:
                resolved_files.append(af)
            else:
                asset_name = af.split("/")[-1] if "/" in af else af
                url_path = af.lstrip("/") if af.startswith("/") else af

                referencing_files = []
                for path, content in current_files.items():
                    if asset_name in content or url_path in content or af in content:
                        referencing_files.append(path)

                if referencing_files:
                    for rf in referencing_files[:3]:
                        if rf not in resolved_files:
                            resolved_files.append(rf)
                        existing = missing_asset_instructions.get(rf, "")
                        new_instr = f"Asset '{af}' is missing (404). Replace its reference with a working placeholder URL (e.g., https://placehold.co/300x300?text={asset_name.split('.')[0]})"
                        missing_asset_instructions[rf] = f"{existing}; {new_instr}" if existing else new_instr

                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  📎 Missing asset '{af}' → patching {referencing_files[:3]}"})
                else:
                    for fallback in server_config_candidates(current_files):
                        if fallback not in resolved_files:
                            resolved_files.append(fallback)
                            missing_asset_instructions[fallback] = missing_asset_instructions.get(fallback, "") + f"; Fix: '{af}' returns 404"
                            break

        if not resolved_files:
            await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": "⚠️ Could not resolve affected files. Falling back to error-based repair..."})
            return await self.repair_files(current_files, fix_suggestions)

        files_to_fix = resolved_files[:5]
        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🔧 Targeted fix on {len(files_to_fix)} files: {files_to_fix}"})

        result = current_files.copy()
        changed_files = []

        for path in files_to_fix:
            if path not in current_files:
                continue

            original = current_files[path]

            file_specific_instructions = ""
            if path in missing_asset_instructions:
                file_specific_instructions = f"\n\nSPECIFIC MISSING ASSET FIXES FOR THIS FILE:\n{missing_asset_instructions[path]}"

            prompt = f"""
SURGICAL FIX — Return ONLY the specific changes needed.

TARGET FILE: {path}
ISSUES TO FIX:
{fixes_prompt}
{file_specific_instructions}

CURRENT CODE:
```
{original}
```

YOUR TASK:
Fix ONLY the issues listed. Return SEARCH/REPLACE blocks for the exact changes.
Do NOT rewrite the entire file. Change the MINIMUM necessary.

FORMAT:
<<<<<<< SEARCH
exact lines to find in the current code
=======
replacement lines
>>>>>>> REPLACE

If no change is needed for this file, return: NO_CHANGES_NEEDED
"""
            try:
                response = await client.generate(prompt)
                response = response.replace("```diff", "").replace("```", "").strip()

                if "NO_CHANGES_NEEDED" in response:
                    continue

                patched = self._apply_patches(original, response, path)

                if patched != original:
                    result[path] = patched
                    changed_files.append(path)
                    await sm.emit("file_generated", {"path": path, "content": patched, "status": "patched"})
                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  ✅ Surgical fix applied to {path}"})
                else:
                    await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  ⚠️ Patch didn't apply for {path}, using full fix..."})
                    from app.core.stack_profiles import detect_stack
                    repair_profile = detect_stack("", "auto")
                    repair_rules = repair_profile.get_virtuoso_rules_text()
                    full_code = await self._full_fix_single_file(client, path, original, fixes_prompt, repair_rules)
                    if full_code and full_code != original:
                        result[path] = full_code
                        changed_files.append(path)
                        await sm.emit("file_generated", {"path": path, "content": full_code, "status": "repaired"})

            except Exception as e:
                await sm.emit("agent_log", {
                    "agent_name": "VIRTUOSO",
                    "message": f"⚠️ Fix failed for {path}: {str(e)[:60]}"
                })

        # --- CASCADE DETECTION ---
        if changed_files:
            cascade_files = self._find_cascade_files(changed_files, result)
            if cascade_files:
                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"🔗 Cascade: checking {len(cascade_files)} dependent files"})
                for cascade_path in cascade_files:
                    if cascade_path in result and cascade_path not in changed_files:
                        try:
                            cascade_code = await self._fix_cascade_file(
                                client, cascade_path, result[cascade_path],
                                changed_files, result
                            )
                            if cascade_code and cascade_code != result[cascade_path]:
                                result[cascade_path] = cascade_code
                                await sm.emit("file_generated", {"path": cascade_path, "content": cascade_code, "status": "cascade_fix"})
                                await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"  🔗 Cascade-fixed {cascade_path}"})
                        except Exception as cas_err:
                            logger.warning(f"Cascade fix failed for {cascade_path}: {cas_err}")

        if changed_files:
            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"✅ Targeted fixes applied to {len(changed_files)} files"
            })
        else:
            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": "⚠️ No patches applied. Files may already be correct or errors unclear."
            })

        return result

    async def rewrite_files(
        self,
        current_files: dict,
        affected_files: list,
        root_cause: str
    ) -> dict:
        """Completely regenerate specific files from scratch."""
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_repairer")
        sm = SocketManager()

        files_to_rewrite = affected_files[:3]

        if not files_to_rewrite:
            return await self.repair_files(current_files, [root_cause])

        context_files = {k: v for k, v in current_files.items() if k not in files_to_rewrite}
        context_summary = "\n".join(
            f"- {path} ({len(content)} chars)" for path, content in list(context_files.items())[:10]
        )

        prompt = f"""
You are regenerating files from scratch due to major issues.

**ROOT CAUSE:** {root_cause}

**FILES TO REGENERATE:** {json.dumps(files_to_rewrite)}

**OTHER PROJECT FILES (for context):**
{context_summary}

**YOUR TASK:**
Write complete, correct implementations for the files listed above.
The new code must integrate with the rest of the project.

Return JSON:
{{
  "file1.py": "complete new content",
  "file2.js": "complete new content"
}}
"""

        try:
            response = await client.generate(prompt, json_mode=True)
            cleaned = response.replace("```json", "").replace("```", "").strip()
            rewritten = json.loads(cleaned, strict=False)

            for path, content in rewritten.items():
                if path.endswith(".json") and isinstance(content, str):
                    try:
                        json.loads(content, strict=False)
                    except json.JSONDecodeError as e:
                        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ Invalid JSON content in {path} (rewrite): {e}"})
                        fixed_content = re.sub(r',\s*([}\]])', r'\1', content)
                        try:
                            json.loads(fixed_content, strict=False)
                            rewritten[path] = fixed_content
                        except Exception:
                            rewritten[path] = "{}"

            result = current_files.copy()
            result.update(rewritten)

            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"✅ Rewrote {len(rewritten)} files from scratch"
            })

            return result

        except Exception as e:
            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"⚠️ Rewrite failed: {str(e)[:60]}. Falling back..."
            })
            return await self.repair_files(current_files, [root_cause])

    async def add_missing_dependencies(
        self,
        current_files: dict,
        errors: list
    ) -> dict:
        """Add missing imports or dependencies to fix import/module errors."""
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_repairer")
        sm = SocketManager()

        error_summary = "\n".join(f"- {e[:150]}" for e in errors[:5])

        config_files = {}
        for path in ["package.json", "requirements.txt", "tsconfig.json"]:
            if path in current_files:
                config_files[path] = current_files[path]

        config_content = "\n".join(
            f"--- {p} ---\n{c[:500]}\n" for p, c in config_files.items()
        ) if config_files else "No config files found."

        prompt = f"""
You are fixing import/dependency errors.

**ERRORS:**
{error_summary}

**CURRENT CONFIG FILES:**
{config_content}

**YOUR TASK:**
1. Identify missing imports or dependencies
2. Update relevant files to add them
3. Return ONLY the files that need changes

Return JSON:
{{
  "package.json": "updated content with missing deps",
  "src/app.js": "updated content with correct imports"
}}
"""

        try:
            response = await client.generate(prompt, json_mode=True)
            cleaned = response.replace("```json", "").replace("```", "").strip()
            fixes = json.loads(cleaned, strict=False)

            for path, content in fixes.items():
                if path.endswith(".json") and isinstance(content, str):
                    try:
                        json.loads(content, strict=False)
                    except json.JSONDecodeError as e:
                        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ Invalid JSON content in {path} (deps): {e}"})
                        fixed_content = re.sub(r',\s*([}\]])', r'\1', content)
                        try:
                            json.loads(fixed_content, strict=False)
                            fixes[path] = fixed_content
                        except Exception:
                            fixes[path] = "{}"

            result = current_files.copy()
            result.update(fixes)

            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"✅ Added missing dependencies in {len(fixes)} files"
            })

            return result

        except Exception as e:
            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"⚠️ Dependency fix failed: {str(e)[:60]}. Falling back..."
            })
            return await self.repair_files(current_files, errors)

    async def fix_configuration(
        self,
        current_files: dict,
        root_cause: str
    ) -> dict:
        """Fix configuration files only (package.json, tsconfig, vite.config, etc.)."""
        from app.core.local_model import HybridModelClient
        from app.core.socket_manager import SocketManager

        client = HybridModelClient(agent_name="virtuoso_repairer")
        sm = SocketManager()

        config_patterns = [
            "package.json", "tsconfig.json", "tsconfig.app.json",
            "vite.config", "next.config", "tailwind.config",
            "postcss.config", ".eslintrc", "webpack.config",
            "requirements.txt", "pyproject.toml"
        ]
        config_files = {}
        for path, content in current_files.items():
            basename = path.split("/")[-1].split("\\")[-1]
            if any(pat in basename for pat in config_patterns):
                config_files[path] = content

        if not config_files:
            return await self.repair_files(current_files, [root_cause])

        config_content = "\n".join(
            f"--- {p} ---\n{c}\n" for p, c in config_files.items()
        )

        prompt = f"""
You are fixing configuration issues in a project.

**ROOT CAUSE:** {root_cause}

**CURRENT CONFIG FILES:**
{config_content}

**YOUR TASK:**
Fix ONLY the configuration files to resolve the root cause.
Do not modify source code files.

Return JSON with fixed config files:
{{
  "package.json": "fixed content",
  "tsconfig.json": "fixed content"
}}
"""

        try:
            response = await client.generate(prompt, json_mode=True)
            cleaned = response.replace("```json", "").replace("```", "").strip()
            fixes = json.loads(cleaned, strict=False)

            for path, content in fixes.items():
                if path.endswith(".json") and isinstance(content, str):
                    try:
                        json.loads(content, strict=False)
                    except json.JSONDecodeError as e:
                        await sm.emit("agent_log", {"agent_name": "VIRTUOSO", "message": f"⚠️ Invalid JSON content in {path} (config): {e}"})
                        fixed_content = re.sub(r',\s*([}\]])', r'\1', content)
                        try:
                            json.loads(fixed_content, strict=False)
                            fixes[path] = fixed_content
                        except Exception:
                            fixes[path] = "{}"

            result = current_files.copy()
            result.update(fixes)

            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"✅ Fixed {len(fixes)} config files"
            })

            return result

        except Exception as e:
            await sm.emit("agent_log", {
                "agent_name": "VIRTUOSO",
                "message": f"⚠️ Config fix failed: {str(e)[:60]}. Falling back..."
            })
            return await self.repair_files(current_files, [root_cause])
