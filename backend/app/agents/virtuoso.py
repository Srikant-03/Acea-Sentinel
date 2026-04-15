# ACEA Sentinel - The Virtuoso Agent (HYBRID)
# Facade: delegates to VirtuosoGenerator, VirtuosoRepairer, and normalizer utilities.
#
# Split into focused modules:
#   - virtuoso_generator.py  → batch/sequential code generation
#   - virtuoso_repairer.py   → repair strategies (targeted, rewrite, deps, config)
#   - virtuoso_normalizer.py → pure utility functions (path normalization, JSON parsing, etc.)
#
# This file preserves the VirtuosoAgent class interface so all existing call sites
# (orchestrator.py, endpoints.py) continue to work without changes.

import logging

from app.agents.virtuoso_generator import VirtuosoGenerator
from app.agents.virtuoso_repairer import VirtuosoRepairer

logger = logging.getLogger(__name__)


class VirtuosoAgent:
    """
    Facade that delegates to focused sub-modules.

    Callers:
        - orchestrator.py: generate_from_blueprint, repair_files, repair_files_targeted,
                           rewrite_files, add_missing_dependencies, fix_configuration
        - endpoints.py:    VirtuosoAgent() instantiation + generate_from_blueprint
    """

    def __init__(self):
        self.generator = VirtuosoGenerator()
        self.repairer = VirtuosoRepairer()
        # Preserve legacy attribute
        self.model = None

    # ── Generation ──────────────────────────────────────────────────

    async def generate_from_blueprint(self, blueprint: dict, existing_files: dict = None, errors: list = None) -> dict:
        return await self.generator.generate_from_blueprint(blueprint, existing_files, errors)

    async def batch_generate_files(self, file_list: list, context: str, existing_files: dict = None) -> dict:
        return await self.generator.batch_generate_files(file_list, context, existing_files)

    async def sequential_generate_files(self, file_list: list, context: str, existing_files: dict = None) -> dict:
        return await self.generator.sequential_generate_files(file_list, context, existing_files)

    # ── Repair Strategies ──────────────────────────────────────────

    async def repair_files(self, existing_files: dict, errors: list) -> dict:
        return await self.repairer.repair_files(existing_files, errors)

    async def repair_files_targeted(self, current_files: dict, affected_files: list, fix_suggestions: list) -> dict:
        return await self.repairer.repair_files_targeted(current_files, affected_files, fix_suggestions)

    async def rewrite_files(self, current_files: dict, affected_files: list, root_cause: str) -> dict:
        return await self.repairer.rewrite_files(current_files, affected_files, root_cause)

    async def add_missing_dependencies(self, current_files: dict, errors: list) -> dict:
        return await self.repairer.add_missing_dependencies(current_files, errors)

    async def fix_configuration(self, current_files: dict, root_cause: str) -> dict:
        return await self.repairer.fix_configuration(current_files, root_cause)