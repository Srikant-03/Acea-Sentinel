
import os
import tempfile
import pytest
from app.core.config import settings
from app.api.endpoints import router
from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI()
app.include_router(router)
client = TestClient(app)

def test_config_fixes():
    """Verify Phase 1 config fixes."""
    # check PROJECTS_DIR uses tempfile
    expected_root = tempfile.gettempdir()
    assert str(settings.PROJECTS_DIR).startswith(expected_root), \
        f"PROJECTS_DIR {settings.PROJECTS_DIR} should start with tempdir {expected_root}"

    # check JWT secret is available (via property, not raw field)
    assert settings.jwt_secret_key is not None
    assert len(settings.jwt_secret_key) >= 32

def test_debug_endpoint_requires_auth():
    """Verify debug endpoint returns 401 without auth token."""
    response = client.post("/debug/non_existent_project_id_12345")
    assert response.status_code == 401

def test_generate_docs_endpoint_requires_auth():
    """Verify generate-docs endpoint returns 401 without auth token."""
    response = client.post("/generate-docs/non_existent_project_id_12345")
    assert response.status_code == 401

def test_model_client_delegation():
    """Verify local_model.HybridModelClient delegates to core client."""
    from app.core.local_model import HybridModelClient
    
    # Mock the core client to avoid actual API calls
    class MockCoreClient:
        async def generate(self, prompt):
            class Response:
                output = "Mocked Cloud Response"
            return Response()

    client = HybridModelClient_Class = HybridModelClient()
    client._core_client = MockCoreClient()
    
    # Test delegation
    import asyncio
    response = asyncio.run(client.generate("Test prompt"))
    assert response == "Mocked Cloud Response"

