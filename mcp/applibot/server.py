"""
Applibot MCP Server implementation.
"""

from __future__ import annotations

import json
from typing import Optional
import httpx
from mcp.server.mcpserver import MCPServer

from mcp.applibot.client import ApplibotClient
from mcp.applibot.config import ApplibotConfig, load_config
from mcp.applibot.tools import register_data_tools, register_generate_tools, register_user_history_tools
from mcp.applibot.local_tools import register_local_tools


def create_server(
    config: Optional[ApplibotConfig] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> MCPServer:
    """Create and configure the Applibot MCP server instance."""
    app_config = config or load_config()

    server = MCPServer(
        name="applibot_mcp",
        title="Applibot MCP Server",
        description="MCP server connecting agents to Applibot RAG backend (resumes, memories, and job form-fill).",
        version="0.1.0",
    )

    client_holder: dict[str, Optional[ApplibotClient]] = {"client": None}

    def get_client() -> ApplibotClient:
        if client_holder["client"] is None:
            client_holder["client"] = ApplibotClient(app_config, client=http_client)
        return client_holder["client"]

    # Register fast read-only MCP resources
    @server.resource(
        "applibot://resume/latest",
        name="latest_resume",
        title="Latest Resume Text",
        description="Instant read-only access to user's latest resume in markdown format.",
        mime_type="text/markdown",
    )
    async def resource_latest_resume() -> str:
        client = get_client()
        try:
            data = await client.request("GET", "/resumes/latest", use_cache=True)
            if isinstance(data, dict):
                return data.get("content") or json.dumps(data, indent=2)
            return str(data)
        except Exception as e:
            return f"# Resume unavailable\n\n{client._handle_error(e, 'resource_latest_resume')}"

    @server.resource(
        "applibot://memories/summary",
        name="memories_summary",
        title="Memories Summary Index",
        description="Read-only index of user's stored memories for rapid context matching.",
        mime_type="application/json",
    )
    async def resource_memories_summary() -> str:
        client = get_client()
        try:
            data = await client.request("GET", "/memories/", params={"limit": 50})
            return json.dumps(data, indent=2)
        except Exception as e:
            return json.dumps({"error": client._handle_error(e, "resource_memories_summary")})

    # Register data tools (resume, memory, form-fill) — always active
    register_data_tools(server, get_client)

    # Register user profile, API key, and history tools — always active
    register_user_history_tools(server, get_client)

    # Conditionally register generation tools
    if app_config.disable_server_generation:
        # Local mode: render prompt templates for the agent's own LLM
        register_local_tools(server, get_client)
    else:
        # Server mode: proxy to Applibot's server-side LLM endpoints
        register_generate_tools(server, get_client)

    return server

