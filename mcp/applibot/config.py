"""
Configuration management for Applibot MCP Server.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field
import yaml


class ApplibotConfig(BaseModel):
    """Configuration settings for Applibot MCP server."""

    api_url: str = Field(
        default="https://applibot.io",
        description="Base URL for the Applibot backend API",
    )
    api_token: str = Field(
        default="",
        description="JWT bearer token for Applibot authentication",
    )
    timeout_seconds: float = Field(
        default=30.0,
        description="HTTP request timeout in seconds",
    )
    max_retries: int = Field(
        default=3,
        description="Max retry attempts for transient network failures",
    )
    cache_ttl_seconds: int = Field(
        default=3600,
        description="Local cache TTL in seconds for static data (e.g. resume)",
    )
    disable_server_generation: bool = Field(
        default=False,
        description=(
            "When True, the 7 server-side LLM generate tools (cover letter, EOI, "
            "ATS resume, DM reply, ask, extract meta, match details) are replaced "
            "with local 'render' tools that assemble prompt templates for the agent's "
            "own LLM to process. Data-only tools (resume, memory, history) are unaffected."
        ),
    )


def load_config(config_path: Optional[str | Path] = None) -> ApplibotConfig:
    """Load configuration from a YAML file, environment variables, or defaults.

    Priority order:
    1. Environment variables (APPLIBOT_URL, APPLIBOT_TOKEN, APPLIBOT_DISABLE_SERVER_GENERATION)
    2. Explicit YAML file passed via config_path
    3. Default config locations (config/config.yaml or ~/.applibot-agent/config.yaml)
    4. Default values
    """
    data: dict = {}

    candidate_paths: list[Path] = []
    if config_path:
        candidate_paths.append(Path(config_path))
    else:
        candidate_paths.extend([
            Path("config/config.yaml"),
            Path("config.yaml"),
            Path.home() / ".applibot-agent" / "config.yaml",
        ])

    for p in candidate_paths:
        if p.is_file():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    raw = yaml.safe_load(f) or {}
                    if "applibot" in raw:
                        data = raw["applibot"]
                    else:
                        data = raw
                break
            except Exception:
                pass

    # Environment variables override file config
    env_url = os.getenv("APPLIBOT_URL") or os.getenv("APPLIBOT_API_URL")
    if env_url:
        data["api_url"] = env_url

    env_token = os.getenv("APPLIBOT_TOKEN")
    if env_token:
        data["api_token"] = env_token

    env_disable_gen = os.getenv("APPLIBOT_DISABLE_SERVER_GENERATION")
    if env_disable_gen is not None:
        data["disable_server_generation"] = env_disable_gen.lower() in ("true", "1", "yes")

    return ApplibotConfig(**data)
