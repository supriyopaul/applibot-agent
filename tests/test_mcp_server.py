"""
Unit and integration tests for Applibot MCP Server.
"""

import json
import pytest
import httpx
from pydantic import ValidationError

from mcp.applibot.config import ApplibotConfig, load_config
from mcp.applibot.models import (
    BulkCreateMemoriesInput,
    BulkMemoryItem,
    FormField,
    ResponseFormat,
    SaveMemoryInput,
    SearchMemoriesInput,
    StructuredFormFillInput,
    UploadResumeInput,
)
from mcp.applibot.server import create_server


def test_config_defaults_and_overrides(monkeypatch):
    # Test defaults
    cfg = ApplibotConfig()
    assert cfg.api_url == "https://applibot.io"
    assert cfg.api_token == ""
    assert cfg.timeout_seconds == 30.0

    # Test environment variable override
    monkeypatch.setenv("APPLIBOT_URL", "https://custom.applibot.io")
    monkeypatch.setenv("APPLIBOT_TOKEN", "test-token-12345")
    loaded = load_config()
    assert loaded.api_url == "https://custom.applibot.io"
    assert loaded.api_token == "test-token-12345"


def test_server_creation_and_tool_inventory():
    server = create_server(config=ApplibotConfig(disable_server_generation=False))
    assert server.name == "applibot_mcp"

    expected_tools = [
        # Resume tools
        "applibot_get_resume",
        "applibot_list_resumes",
        "applibot_upload_resume",
        "applibot_delete_resume",
        "applibot_get_resume_status",
        # Memory tools
        "applibot_list_memories",
        "applibot_search_memories",
        "applibot_save_memory",
        "applibot_format_memory",
        "applibot_delete_memory",
        "applibot_bulk_create_memories",
        "applibot_export_memories",
        # Application & Generation tools
        "applibot_form_fill_structured",
        "applibot_match_details",
        "applibot_generate_cover_letter",
        "applibot_generate_eoi",
        "applibot_generate_ats_resume",
        "applibot_generate_dm_reply",
        "applibot_ask",
        "applibot_extract_meta",
        # User profile & API key tools
        "applibot_validate_token",
        "applibot_get_user_details",
        "applibot_get_api_key",
        "applibot_update_api_key",
        "applibot_delete_api_key",
        # History & feedback tools
        "applibot_get_history",
        "applibot_get_history_detail",
        "applibot_get_history_analytics",
        "applibot_set_history_favorite",
        "applibot_submit_history_feedback",
        "applibot_delete_history",
    ]

    registered_tools = [t.name for t in server._tool_manager.list_tools()]
    for tool_name in expected_tools:
        assert tool_name in registered_tools, f"Missing tool: {tool_name}"
    assert len(registered_tools) == len(expected_tools)


def test_pydantic_model_validation():
    # Valid structured form fill
    valid_input = StructuredFormFillInput(
        fields=[
            FormField(field_name="First Name", field_type="text", required=True),
            FormField(field_name="Salary", field_type="text", required=False),
        ],
        job_description="Senior Software Engineer at Acme Corp",
    )
    assert len(valid_input.fields) == 2
    assert valid_input.response_format == ResponseFormat.JSON

    # Invalid - empty fields list
    with pytest.raises(ValidationError):
        StructuredFormFillInput(fields=[])

    # Strips whitespace automatically
    mem = SaveMemoryInput(text="  US Citizen with full work rights  ")
    assert mem.text == "US Citizen with full work rights"

    # Resume upload validation
    with pytest.raises(ValidationError):
        UploadResumeInput(content="short")


@pytest.mark.asyncio
async def test_mock_resume_and_memory_mutations():
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        url_path = request.url.path
        method = request.method
        if url_path == "/resumes/" and method == "POST":
            body = json.loads(request.content)
            return httpx.Response(200, json={"id": 42, "content": body["content"], "created_at": "2026-08-16T12:00:00"})
        elif url_path == "/resumes/42" and method == "DELETE":
            return httpx.Response(200, json={"message": "Resume with id 42 deleted successfully."})
        elif url_path == "/memories/" and method == "POST":
            body = json.loads(request.content)
            return httpx.Response(200, json={"id": "sha_123", "text": body["text"], "user_id": "u1"})
        elif url_path == "/memories/sha_123" and method == "DELETE":
            return httpx.Response(200, json={"status": "Info deleted successfully", "id": "sha_123"})
        elif url_path == "/dm-reply/" and method == "POST":
            return httpx.Response(200, json={"dm_response": "Hi recruiter, thanks for reaching out!"})
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(api_url="https://applibot.io", api_token="valid-token")
    server = create_server(config=config, http_client=mock_http_client)

    # 1. Upload Resume
    res_upload = await server.call_tool(
        "applibot_upload_resume",
        {"params": {"content": "# Experienced Staff Software Engineer\n10+ years experience"}},
    )
    assert "ID: 42" in res_upload.content[0].text

    # 2. Delete Resume
    res_delete_resume = await server.call_tool("applibot_delete_resume", {"params": {"resume_id": 42}})
    assert "deleted resume 42" in res_delete_resume.content[0].text

    # 3. Save Memory
    res_save_mem = await server.call_tool(
        "applibot_save_memory",
        {"params": {"text": "Targeting hybrid or remote roles in NYC / London", "format": True}},
    )
    assert "ID: sha_123" in res_save_mem.content[0].text

    # 4. Delete Memory
    res_delete_mem = await server.call_tool("applibot_delete_memory", {"params": {"info_id": "sha_123"}})
    assert "deleted memory 'sha_123'" in res_delete_mem.content[0].text

    # 5. DM Reply
    res_dm = await server.call_tool(
        "applibot_generate_dm_reply",
        {"params": {"dm": "Hi, are you interested in a Senior Staff role?"}},
    )
    assert "thanks for reaching out" in res_dm.content[0].text


@pytest.mark.asyncio
async def test_actionable_error_handling():
    async def error_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/resumes/latest":
            return httpx.Response(401, json={"detail": "Invalid or expired JWT token"})
        return httpx.Response(500, json={"detail": "Internal error"})

    transport = httpx.MockTransport(error_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(api_url="https://applibot.io", api_token="bad-token")
    server = create_server(config=config, http_client=mock_http_client)

    result = await server.call_tool("applibot_get_resume", {"params": {}})
    output = result.content[0].text
    assert "Authentication failed" in output
    assert "APPLIBOT_TOKEN" in output


@pytest.mark.asyncio
async def test_resources():
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/resumes/latest":
            return httpx.Response(200, json={"content": "# Resume for Alex"})
        elif request.url.path == "/memories/":
            return httpx.Response(200, json=[{"key": "role", "value": "Senior Engineer"}])
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(api_url="https://applibot.io", api_token="test-token")
    server = create_server(config=config, http_client=mock_http_client)

    # Read latest resume resource
    content_list = await server.read_resource("applibot://resume/latest")
    assert len(content_list) > 0
    assert "Resume for Alex" in content_list[0].content

    # Read memories resource
    mem_content = await server.read_resource("applibot://memories/summary")
    assert len(mem_content) > 0
    assert "Senior Engineer" in mem_content[0].content


def test_client_url_normalization():
    from mcp.applibot.client import ApplibotClient
    cfg = ApplibotConfig(api_url="https://applibot.io/")
    client = ApplibotClient(cfg)
    assert str(client._client.base_url).rstrip("/") == "https://applibot-backend-4psksrpxea-uc.a.run.app"


@pytest.mark.asyncio
async def test_form_fill_structured_fallback():
    async def fallback_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/form-fill/structured":
            return httpx.Response(404, json={"detail": "Not found"})
        elif request.url.path == "/form-fill/":
            body = json.loads(request.content)
            assert "question" in body
            assert "Expected Compensation" in body["question"]
            return httpx.Response(200, json={"filled_form": "47 LPA", "text": "47 LPA"})
        return httpx.Response(500, json={"detail": "Unexpected path"})

    transport = httpx.MockTransport(fallback_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(api_url="https://applibot.io", api_token="test-token")
    server = create_server(config=config, http_client=mock_http_client)

    params = {
        "params": {
            "fields": [{"field_name": "Expected Compensation", "context": "Annual"}],
            "job_description": "Senior Engineer",
            "response_format": "json"
        }
    }
    result = await server.call_tool("applibot_form_fill_structured", params)
    output = result.content[0].text
    assert "47 LPA" in output


def test_client_url_normalization_variations():
    from mcp.applibot.client import ApplibotClient
    for url in ["https://applibot.io", "http://applibot.io/", "applibot.io", "www.applibot.io"]:
        cfg = ApplibotConfig(api_url=url)
        client = ApplibotClient(cfg)
        assert str(client._client.base_url).rstrip("/") == "https://applibot-backend-4psksrpxea-uc.a.run.app"


def test_config_api_url_env_alias(monkeypatch):
    monkeypatch.delenv("APPLIBOT_URL", raising=False)
    monkeypatch.setenv("APPLIBOT_API_URL", "https://api-env.applibot.io")
    loaded = load_config()
    assert loaded.api_url == "https://api-env.applibot.io"


@pytest.mark.asyncio
async def test_client_retry_with_asyncio_sleep():
    from mcp.applibot.client import ApplibotClient
    attempts = 0

    async def flaky_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(500, json={"detail": "Temporary server error"})
        return httpx.Response(200, json={"status": "ok"})

    transport = httpx.MockTransport(flaky_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot-backend-4psksrpxea-uc.a.run.app")

    cfg = ApplibotConfig(max_retries=2)
    client = ApplibotClient(cfg, client=mock_http_client)
    res = await client.request("GET", "/health")
    assert res == {"status": "ok"}
    assert attempts == 2


# =========================================================================
# LOCAL GENERATION MODE TESTS
# =========================================================================

# Data-only tools that are always registered regardless of mode
DATA_TOOLS = [
    "applibot_get_resume",
    "applibot_list_resumes",
    "applibot_upload_resume",
    "applibot_delete_resume",
    "applibot_get_resume_status",
    "applibot_list_memories",
    "applibot_search_memories",
    "applibot_save_memory",
    "applibot_format_memory",
    "applibot_delete_memory",
    "applibot_bulk_create_memories",
    "applibot_export_memories",
    "applibot_validate_token",
    "applibot_get_user_details",
    "applibot_get_api_key",
    "applibot_update_api_key",
    "applibot_delete_api_key",
    "applibot_get_history",
    "applibot_get_history_detail",
    "applibot_get_history_analytics",
    "applibot_set_history_favorite",
    "applibot_submit_history_feedback",
    "applibot_delete_history",
]

# Server-side LLM generate tools (old mode)
SERVER_GENERATE_TOOLS = [
    "applibot_form_fill_structured",
    "applibot_match_details",
    "applibot_generate_cover_letter",
    "applibot_generate_eoi",
    "applibot_generate_ats_resume",
    "applibot_generate_dm_reply",
    "applibot_ask",
    "applibot_extract_meta",
]

# Local render tools (new mode)
LOCAL_RENDER_TOOLS = [
    "applibot_render_form_fill_structured",
    "applibot_render_cover_letter",
    "applibot_render_eoi",
    "applibot_render_ats_resume",
    "applibot_render_dm_reply",
    "applibot_render_ask",
    "applibot_render_extract_meta",
    "applibot_render_match_details",
]


def test_local_generation_mode_tool_inventory():
    """When disable_server_generation=True, render tools replace generate tools."""
    config = ApplibotConfig(disable_server_generation=True)
    server = create_server(config=config)

    registered_tools = [t.name for t in server._tool_manager.list_tools()]

    # Data tools always present
    for tool_name in DATA_TOOLS:
        assert tool_name in registered_tools, f"Missing data tool: {tool_name}"

    # Local render tools present
    for tool_name in LOCAL_RENDER_TOOLS:
        assert tool_name in registered_tools, f"Missing render tool: {tool_name}"

    # Server generate tools NOT present
    for tool_name in SERVER_GENERATE_TOOLS:
        assert tool_name not in registered_tools, f"Generate tool should NOT be registered: {tool_name}"

    expected_total = len(DATA_TOOLS) + len(LOCAL_RENDER_TOOLS)
    assert len(registered_tools) == expected_total, (
        f"Expected {expected_total} tools, got {len(registered_tools)}: {registered_tools}"
    )


def test_server_generation_mode_tool_inventory():
    """When disable_server_generation=False (default), generate tools are registered."""
    config = ApplibotConfig(disable_server_generation=False)
    server = create_server(config=config)

    registered_tools = [t.name for t in server._tool_manager.list_tools()]

    # Data tools always present
    for tool_name in DATA_TOOLS:
        assert tool_name in registered_tools, f"Missing data tool: {tool_name}"

    # Server generate tools present
    for tool_name in SERVER_GENERATE_TOOLS:
        assert tool_name in registered_tools, f"Missing generate tool: {tool_name}"

    # Local render tools NOT present
    for tool_name in LOCAL_RENDER_TOOLS:
        assert tool_name not in registered_tools, f"Render tool should NOT be registered: {tool_name}"


def test_config_disable_server_generation_env(monkeypatch):
    """APPLIBOT_DISABLE_SERVER_GENERATION env var controls the flag."""
    monkeypatch.setenv("APPLIBOT_DISABLE_SERVER_GENERATION", "true")
    loaded = load_config()
    assert loaded.disable_server_generation is True

    monkeypatch.setenv("APPLIBOT_DISABLE_SERVER_GENERATION", "false")
    loaded = load_config()
    assert loaded.disable_server_generation is False

    monkeypatch.setenv("APPLIBOT_DISABLE_SERVER_GENERATION", "1")
    loaded = load_config()
    assert loaded.disable_server_generation is True


@pytest.mark.asyncio
async def test_render_cover_letter_returns_prompt():
    """Render cover letter tool fetches data and returns assembled prompt, not generated text."""
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/resumes/latest":
            return httpx.Response(200, json={"content": "# Alex Mercer\nSenior Engineer with 10 years experience"})
        elif "/memories/search" in str(request.url):
            return httpx.Response(200, json=[{"text": "Python expert, FastAPI, Docker"}])
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(
        api_url="https://applibot.io",
        api_token="test-token",
        disable_server_generation=True,
    )
    server = create_server(config=config, http_client=mock_http_client)

    result = await server.call_tool(
        "applibot_render_cover_letter",
        {"params": {
            "job_description": "Senior Python Engineer at TechCorp. Requires 8+ years Python.",
            "company_name": "TechCorp",
            "role_title": "Senior Python Engineer",
        }},
    )
    output = result.content[0].text

    # Should contain the assembled prompt, not a generated cover letter
    assert "LOCAL GENERATION MODE" in output
    assert "Alex Mercer" in output  # Resume data included
    assert "Senior Python Engineer" in output  # JD context included
    assert "TechCorp" in output  # Company name included
    assert "HUMANIZE ALL WRITTEN CONTENT" in output  # Humanizer instructions included


@pytest.mark.asyncio
async def test_render_match_details_returns_prompt():
    """Render match details tool returns analysis prompt."""
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/resumes/latest":
            return httpx.Response(200, json={"content": "Python, FastAPI, 10 years experience"})
        elif "/memories/search" in str(request.url):
            return httpx.Response(200, json=[])
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(disable_server_generation=True, api_token="test")
    server = create_server(config=config, http_client=mock_http_client)

    result = await server.call_tool(
        "applibot_render_match_details",
        {"params": {"job_description": "Need Python engineer with FastAPI experience"}},
    )
    output = result.content[0].text

    assert "LOCAL GENERATION MODE" in output
    assert "Skills Analysis" in output
    assert "Score: X/10" in output


@pytest.mark.asyncio
async def test_render_tool_handles_missing_resume():
    """Render tools return helpful error when no resume is found."""
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "No resume found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(disable_server_generation=True, api_token="test")
    server = create_server(config=config, http_client=mock_http_client)

    result = await server.call_tool(
        "applibot_render_cover_letter",
        {"params": {"job_description": "Python Engineer role"}},
    )
    output = result.content[0].text
    assert "No resume found" in output or "upload a resume" in output.lower()


@pytest.mark.asyncio
async def test_render_form_fill_structured_returns_prompt():
    """Render structured form fill returns assembled prompt for LLM generation."""
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/resumes/latest":
            return httpx.Response(200, json={"content": "Alex Mercer, 10 yrs experience, Python, FastAPI"})
        elif "/memories/search" in str(request.url):
            return httpx.Response(200, json=[{"text": "Prefers remote work, expected salary 45 LPA"}])
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(mock_handler)
    mock_http_client = httpx.AsyncClient(transport=transport, base_url="https://applibot.io")

    config = ApplibotConfig(disable_server_generation=True, api_token="test")
    server = create_server(config=config, http_client=mock_http_client)

    result = await server.call_tool(
        "applibot_render_form_fill_structured",
        {
            "params": {
                "fields": [
                    {"field_name": "Full Name", "field_type": "text", "required": True},
                    {
                        "field_name": "Are you willing to relocate?",
                        "field_type": "radio",
                        "options": ["Yes", "No"],
                        "required": True,
                    },
                ],
                "job_description": "Staff Software Engineer position at TechCorp",
            }
        },
    )
    output = result.content[0].text

    assert "LOCAL GENERATION MODE" in output
    assert "Full Name" in output
    assert "Are you willing to relocate?" in output
    assert "Yes" in output and "No" in output
    assert "Alex Mercer" in output
    assert "Staff Software Engineer position at TechCorp" in output
    assert "HUMANIZE ALL WRITTEN CONTENT" in output

