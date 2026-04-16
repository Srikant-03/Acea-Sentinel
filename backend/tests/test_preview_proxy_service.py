import pytest
import os
from unittest.mock import AsyncMock

from app.services.preview_proxy_service import PreviewProxyService, PreviewSession


@pytest.fixture
def service():
    return PreviewProxyService()


def make_session(url: str, port=None):
    from datetime import datetime, timedelta

    now = datetime.now()
    return PreviewSession(
        session_id="sess-1",
        project_id="proj-1",
        sandbox_url=url,
        sandbox_port=port,
        created_at=now,
        expires_at=now + timedelta(minutes=30),
    )


def test_build_target_url_keeps_e2b_preview_url_intact(service):
    session = make_session("https://3000-sbxid.e2b.dev", port=3000)

    assert service._build_target_url(session, "/") == "https://3000-sbxid.e2b.dev/"


def test_build_target_url_appends_port_for_raw_host(service):
    session = make_session("https://sbxid.e2b.dev", port=3000)

    assert service._build_target_url(session, "health") == "https://sbxid.e2b.dev:3000/health"


@pytest.mark.asyncio
async def test_proxy_request_uses_normalized_target_url(service):
    session = make_session("https://3000-sbxid.e2b.dev", port=3000)
    service.sessions[session.session_id] = session

    mock_response = AsyncMock()
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "text/html"}
    mock_response.content = b"ok"

    mock_client = AsyncMock()
    mock_client.request.return_value = mock_response
    service._get_http_client = AsyncMock(return_value=mock_client)

    result = await service.proxy_request(session.session_id, "health")

    assert result["status"] == 200
    mock_client.request.assert_awaited_once_with(
        method="GET",
        url="https://3000-sbxid.e2b.dev/health",
        headers={},
        content=None,
    )
