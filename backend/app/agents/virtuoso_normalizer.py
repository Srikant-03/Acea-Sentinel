# ACEA Sentinel - Virtuoso Normalizer
# Pure utility functions for path normalization, JSON parsing,
# cross-reference validation, profile sanitization, and template scaffolding.
#
# Extracted from virtuoso.py to reduce god-file complexity.
# All functions are stateless — no class needed.

import re
import json
import logging
import posixpath

from typing import Dict, List, Optional, Tuple, Set

from app.core.stack_profiles import StackProfile

logger = logging.getLogger(__name__)


def server_config_candidates(existing_files: dict, include_package: bool = False) -> list:
    """
    Return a list of server/config file paths that actually exist in the project.
    Tries both frontend/ (nested) and root (flat) paths.
    """
    base_names = ["server.js", "index.js", "app.js"]
    if include_package:
        base_names.append("package.json")

    found = []
    for name in base_names:
        for candidate in [f"frontend/{name}", name]:
            if candidate in existing_files:
                found.append(candidate)
                break
    return found


def normalize_file_paths(files: dict) -> dict:
    """
    Normalize all file paths in the generated files dict:
    1. Convert backslashes to forward slashes
    2. Strip leading/trailing slashes and ./
    3. Deduplicate paths (last-write-wins)
    4. Skip metadata keys (starting with __)
    """
    normalized = {}
    dedup_log = []

    for path, content in files.items():
        clean = path.strip().replace("\\", "/").strip("/")
        clean = re.sub(r'/+', '/', clean)
        if clean.startswith("./"):
            clean = clean[2:]

        if not clean or clean.startswith("__"):
            continue

        if clean in normalized and clean != path:
            dedup_log.append(f"  Dedup: '{path}' overwrites existing entry for '{clean}'")

        normalized[clean] = content

    if dedup_log:
        logger.info(f"normalize_file_paths: Resolved {len(dedup_log)} path collisions")
        for log_entry in dedup_log:
            logger.debug(log_entry)

    return normalized


def parse_json_robust(raw: str):
    """
    Multi-stage JSON recovery pipeline.
    Returns (dict, None) on success or (None, error_string) on failure.

    Delegates to shared safe_parse_json for stages 1-3, then falls back
    to regex extraction for Virtuoso-specific recovery.
    """
    from app.core.schema_validator import safe_parse_json

    # Stages 1-3: shared parser (direct, strip fences, fix commas)
    result, error = safe_parse_json(raw)
    if result is not None:
        return result, None

    # Stage 4: Regex extraction — find all "filepath": "content" pairs
    cleaned = raw.strip()
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        cleaned = cleaned[first_brace:last_brace + 1]

    try:
        files = {}
        pattern = r'"([^"]+\.[a-zA-Z]{1,5})":\s*"((?:[^"\\]|\\.)*)(?:"|$)'
        matches = re.finditer(pattern, cleaned, re.DOTALL)

        for m in matches:
            filepath = m.group(1)
            content = m.group(2)
            try:
                content = content.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\\\", "\\")
            except Exception:
                pass
            files[filepath] = content

        if len(files) >= 2:
            logger.info(f"parse_json_robust: Recovered {len(files)} files via regex extraction")
            return files, None
    except Exception:
        pass

    return None, error


def validate_cross_references(files: dict) -> dict:
    """
    Post-generation validator: scan all generated files for imports/requires
    that reference files NOT in the generated set. Auto-create missing files.

    Strategy:
    1. Extract all import/require paths from each file
    2. Resolve relative paths against the file's directory
    3. For each reference that doesn't match a generated file:
       a. CSS → create with Tailwind/basic global styles
       b. JS/TS → create empty export stub
       c. Image/asset URL → rewrite reference to use placeholder URL
    """
    created_files = {}
    patched_files = {}

    for filepath, content in files.items():
        if not isinstance(content, str):
            continue

        file_dir = posixpath.dirname(filepath)

        # Extract import/require references
        import_patterns = [
            re.compile(r"""import\s+(?:.*?\s+from\s+)?['"]([^'"]+)['"]"""),
            re.compile(r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
        ]

        for pattern in import_patterns:
            for match in pattern.finditer(content):
                ref_path = match.group(1)

                # Skip node_modules/external packages
                if not ref_path.startswith('.') and not ref_path.startswith('/'):
                    continue

                # Resolve relative path
                if ref_path.startswith('.'):
                    resolved = posixpath.normpath(posixpath.join(file_dir, ref_path))
                else:
                    resolved = ref_path.lstrip('/')

                # Check if the resolved file exists (with common extensions)
                extensions_to_try = ['']
                if '.' not in posixpath.basename(resolved):
                    extensions_to_try = ['.js', '.jsx', '.ts', '.tsx', '.mjs', '/index.js', '/index.ts', '/index.tsx']

                found = False
                for ext in extensions_to_try:
                    candidate = resolved + ext
                    if candidate in files or candidate in created_files:
                        found = True
                        break

                if not found:
                    actual_path = resolved
                    if '.' not in posixpath.basename(resolved):
                        has_ts = any(p.endswith('.ts') or p.endswith('.tsx') for p in files)
                        actual_path = resolved + ('.ts' if has_ts else '.js')

                    if actual_path.endswith('.css'):
                        created_files[actual_path] = """@tailwind base;
@tailwind components;
@tailwind utilities;

/* Global styles */
:root {
  --foreground-rgb: 0, 0, 0;
  --background-rgb: 255, 255, 255;
}

body {
  color: rgb(var(--foreground-rgb));
  background: rgb(var(--background-rgb));
  margin: 0;
  padding: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

* {
  box-sizing: border-box;
  padding: 0;
  margin: 0;
}
"""
                        logger.info(f"CrossRef: Created missing CSS '{actual_path}' (referenced by '{filepath}')")

                    elif actual_path.endswith(('.js', '.jsx', '.ts', '.tsx', '.mjs')):
                        created_files[actual_path] = "// Auto-generated stub\nexport default {};\n"
                        logger.info(f"CrossRef: Created missing JS/TS stub '{actual_path}' (referenced by '{filepath}')")

                    else:
                        logger.warning(f"CrossRef: Unknown type for missing file '{actual_path}' (referenced by '{filepath}')")

        # Check for image URL references in data/config files
        asset_refs = re.findall(r"""['"]/(images|assets|img|static)/([^'"]+)['"]""", content)
        if asset_refs:
            modified_content = content
            for folder, asset_name in asset_refs:
                old_ref = f"/{folder}/{asset_name}"
                clean_name = asset_name.rsplit('.', 1)[0] if '.' in asset_name else asset_name
                clean_name = clean_name.replace('-', '+').replace('_', '+')
                placeholder = f"https://placehold.co/400x300?text={clean_name}"
                modified_content = modified_content.replace(f"'{old_ref}'", f"'{placeholder}'")
                modified_content = modified_content.replace(f'"{old_ref}"', f'"{placeholder}"')
                logger.info(f"CrossRef: Replaced missing asset '{old_ref}' with placeholder in '{filepath}'")

            if modified_content != content:
                patched_files[filepath] = modified_content

    # Apply patches and additions
    result = dict(files)
    result.update(patched_files)
    result.update(created_files)

    total_fixes = len(created_files) + len(patched_files)
    if total_fixes > 0:
        logger.info(f"CrossRef validation: created {len(created_files)} files, patched {len(patched_files)} files")

    return result


def extract_affected_files(errors: list, existing_files: dict) -> list:
    """
    Intelligently extract file paths from error messages.

    Handles:
    - Structured error dicts: {"file": "path", "issue": "...", "fix": "..."}
    - Raw string errors with file paths mentioned
    - URL paths from 404 errors (maps to project files)
    - Fuzzy matching against existing file paths

    Returns a deduplicated list of file paths that need repair.
    """
    affected: Set[str] = set()

    for error in errors:
        # Case 1: Structured error dict
        if isinstance(error, dict):
            if "file" in error:
                path = error["file"].strip().replace("\\", "/").strip("/")
                if path.startswith("./"):
                    path = path[2:]
                affected.add(path)
            if "path" in error:
                path = error["path"].strip().replace("\\", "/").strip("/")
                affected.add(path)
            continue

        # Case 2: Raw string error
        if isinstance(error, str):
            error_str = error

            # Pattern: "FILE: path - instruction"
            match = re.search(r"FILE:\s*([^\s,]+)\s*-\s*(.*)", error_str, re.IGNORECASE)
            if match:
                path = match.group(1).strip()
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
                            affected.add(candidate)
                            found = True
                            break
                    if not found:
                        for sf in ["frontend/server.js", "frontend/index.js", "frontend/app.js"]:
                            if sf in existing_files:
                                affected.add(sf)
                                break
                else:
                    affected.add(path.replace("\\", "/"))
                continue

            # Pattern: "Error in path/to/file.ext"
            match = re.search(r"(?:Error|error|Failed|failed|Issue|issue)\s+(?:in|with|at)\s+([^\s:,]+\.\w+)", error_str)
            if match:
                affected.add(match.group(1).strip().replace("\\", "/"))
                continue

            # Fuzzy match against existing files
            for existing_path in existing_files.keys():
                norm_existing = existing_path.replace("\\", "/")
                filename = norm_existing.split("/")[-1]
                if norm_existing in error_str or filename in error_str:
                    affected.add(norm_existing)

            # 404/routing errors → target server.js
            if not affected and ("404" in error_str or "Not Found" in error_str):
                for sf in ["frontend/server.js", "frontend/index.js", "frontend/app.js"]:
                    if sf in existing_files:
                        affected.add(sf)
                        break

    # Filter to files that actually exist (or are close matches)
    validated = []
    normalized_existing = {p.replace("\\", "/"): p for p in existing_files.keys()}

    for path in affected:
        if path in normalized_existing:
            validated.append(path)
        else:
            filename = path.split("/")[-1]
            for existing_norm, original in normalized_existing.items():
                if existing_norm.endswith("/" + filename) or existing_norm == filename:
                    validated.append(existing_norm)
                    break
            else:
                validated.append(path)

    return list(set(validated))


def sanitize_for_profile(files: dict, profile) -> tuple:
    """
    Remove files that are forbidden by the stack profile.
    For static-html: strips package.json, tailwind configs, postcss configs, etc.
    Returns (cleaned_files, list_of_removed_filenames).
    """
    if profile.id != "static-html":
        return files, []

    forbidden_patterns = [
        "package.json", "package-lock.json", "node_modules",
        "tailwind.config", "postcss.config", "tsconfig.json",
        "webpack.config", "vite.config", "rollup.config",
        ".babelrc", "babel.config", "next.config",
        "angular.json", "nuxt.config",
    ]

    cleaned = {}
    removed = []

    for path, content in files.items():
        basename = path.split("/")[-1].split("\\")[-1]
        if any(basename.startswith(fp) or basename == fp for fp in forbidden_patterns):
            removed.append(basename)
            logger.info(f"Sanitizer: Removed forbidden file '{path}' from static-html project")
        else:
            cleaned[path] = content

    return cleaned, removed


def format_files_for_prompt(files: dict, specific_files: list) -> str:
    """Format specific files for prompt inclusion (truncated to avoid token overflow)."""
    formatted = []
    for path in specific_files:
        if path in files:
            content = files[path][:1500]
            truncated = " (truncated)" if len(files[path]) > 1500 else ""
            formatted.append(f"\n--- {path}{truncated} ---\n{content}\n")
    return "".join(formatted) if formatted else "No matching files found."


def validate_required_files(files: dict, profile: StackProfile) -> dict:
    """
    Validate that all required files exist. Auto-generate missing critical files.
    This prevents install_cmd failures due to missing files.
    """
    import asyncio
    from app.core.socket_manager import SocketManager
    sm = SocketManager()

    auto_generated = {}

    for required_path, description in profile.config_files.items():
        if required_path not in files:
            template = _get_file_template(required_path)
            if template is not None:
                auto_generated[required_path] = template

    if auto_generated:
        asyncio.create_task(sm.emit("agent_log", {
            "agent_name": "VIRTUOSO",
            "message": f"🔧 Auto-generated {len(auto_generated)} missing critical files: {', '.join(auto_generated.keys())}"
        }))
        files.update(auto_generated)

    return files


def _get_file_template(required_path: str) -> Optional[str]:
    """Return a template for a commonly required file, or None if unknown."""
    templates = {
        "bin/rails": """#!/usr/bin/env ruby
APP_PATH = File.expand_path('../config/application', __dir__)
require_relative '../config/boot'
require 'rails/commands'
""",
        "bin/bundle": """#!/usr/bin/env ruby
ENV['BUNDLE_GEMFILE'] ||= File.expand_path('../Gemfile', __dir__)
require 'bundler/setup'
load Gem.bin_path('bundler', 'bundle')
""",
        "bin/setup": """#!/usr/bin/env ruby
require 'fileutils'
APP_ROOT = File.expand_path('..', __dir__)

def system!(*args)
  system(*args) || abort("\\n== Command #{args} failed ==")
end

FileUtils.chdir APP_ROOT do
  puts '== Installing dependencies =='
  system! 'gem install bundler --conservative'
  system('bundle check') || system!('bundle install')
end
""",
        "manage.py": """#!/usr/bin/env python
import os
import sys

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed?"
        ) from exc
    execute_from_command_line(sys.argv)
""",
        "main.py": """if __name__ == "__main__":
    print("Hello from Python!")
""",
        "artisan": """#!/usr/bin/env php
<?php
define('LARAVEL_START', microtime(true));

require __DIR__.'/vendor/autoload.php';

$app = require_once __DIR__.'/bootstrap/app.php';

$kernel = $app->make(Illuminate\\Contracts\\Console\\Kernel::class);

$status = $kernel->handle(
    $input = new Symfony\\Component\\Console\\Input\\ArgvInput,
    $output = new Symfony\\Component\\Console\\Output\\ConsoleOutput
);

$kernel->terminate($input, $status);

exit($status);
""",
        "frontend/next.config.mjs": """/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
};

export default nextConfig;
""",
        "frontend/vite.config.js": """import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
})
""",
        "frontend/index.html": """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Vite App</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
""",
    }

    if required_path in templates:
        return templates[required_path]

    # Generic package.json fallback
    if required_path.endswith("package.json"):
        return """{
  "name": "app",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "next lint"
  },
  "dependencies": {
    "react": "^18",
    "react-dom": "^18",
    "next": "14.1.0"
  }
}
"""

    return None
