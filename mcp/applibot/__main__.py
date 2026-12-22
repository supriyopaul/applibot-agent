"""
CLI entry point for running the Applibot MCP Server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp.applibot.config import load_config
from mcp.applibot.server import create_server


def main():
    parser = argparse.ArgumentParser(
        description="Applibot MCP Server — Expose Applibot RAG & Form-Fill as Model Context Protocol tools."
    )
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="Path to YAML configuration file (e.g. config/config.yaml)",
    )
    parser.add_argument(
        "--transport",
        "-t",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="Transport mechanism to use (default: stdio)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Host to bind HTTP server to when using streamable-http/sse (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=8000,
        help="Port to listen on when using streamable-http/sse (default: 8000)",
    )

    args = parser.parse_args()

    # Load configuration
    config = load_config(args.config)

    # Initialize MCP Server
    server = create_server(config)

    # Run server
    if args.transport == "stdio":
        server.run(transport="stdio")
    elif args.transport == "streamable-http":
        server.run(transport="streamable-http", host=args.host, port=args.port)
    elif args.transport == "sse":
        server.run(transport="sse", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
