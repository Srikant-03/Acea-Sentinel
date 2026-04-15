# Shared Pydantic request models for ACEA API endpoints.
# Extracted from endpoints.py to support sub-router modularity.

from pydantic import BaseModel, Field, field_validator
from typing import Optional
import re


# ========================= CORE MODELS =========================

class PromptRequest(BaseModel):
    prompt: str
    project_id: str


class CodeGenRequest(BaseModel):
    file_path: str
    description: str


class AuditRequest(BaseModel):
    file_path: str
    code: str


class UpdateFileRequest(BaseModel):
    path: str
    content: str


class AIUpdateRequest(BaseModel):
    file_path: str
    instruction: str


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=5000)
    tech_stack: str = Field(default="Auto-detect")

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, v: str) -> str:
        return v.strip()


class TestGenerationRequest(BaseModel):
    tech_stack: Optional[str] = "Auto-detect"
    run_tests: bool = True


class BrowserValidationRequest(BaseModel):
    validation_level: str = "standard"


class URLValidationRequest(BaseModel):
    url: str
    validation_level: str = "standard"


class FileScanRequest(BaseModel):
    file_path: str


# ========================= AUTH MODELS =========================

class APIKeyRequest(BaseModel):
    api_key: str = Field(..., description="API key for authentication")


# ========================= AUTONOMOUS MODELS =========================

class AutonomousRequest(BaseModel):
    repo_url: str = Field(..., description="Git repository URL")
    objective: str = Field(..., min_length=10, max_length=1000, description="High-level objective")
    branch: Optional[str] = Field(None, description="Branch to checkout")
    tech_stack: str = Field(default="Auto-detect", description="Tech stack preference")
    max_iterations: int = Field(default=3, ge=1, le=10, description="Max self-healing iterations")

    @field_validator('repo_url')
    @classmethod
    def validate_repo_url(cls, v: str) -> str:
        v = v.strip()
        if v.lower().startswith('file://'):
            raise ValueError('file:// URLs are not allowed')
        blocked = ['localhost', '127.0.0.1', '0.0.0.0', '10.', '192.168.', '172.16.']
        for b in blocked:
            if b in v.lower():
                raise ValueError(f'URL pointing to {b} is not allowed')
        if not re.match(r'^https?://|^git@', v):
            raise ValueError('repo_url must start with https://, http://, or git@')
        return v


# ========================= PREVIEW / STUDIO MODELS =========================

class PreviewRequest(BaseModel):
    timeout_minutes: int = 30


class StudioModeRequest(BaseModel):
    timeout_minutes: int = 60


class StudioCommandRequest(BaseModel):
    command: str
    cwd: Optional[str] = None
    timeout: int = 60


class StudioFileRequest(BaseModel):
    path: str
    content: Optional[str] = None


# ========================= RELEASE MODELS =========================

class ReleaseRequest(BaseModel):
    deploy_targets: Optional[list] = None
    generate_readme: bool = True
    generate_cicd: bool = True
