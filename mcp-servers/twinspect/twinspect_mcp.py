"""Twinspect MCP server: compare folders, files, XML and tables from an AI assistant (read only).

Started by gemini-extension.json (uv run ... twinspect_mcp.py) or any MCP host: python twinspect_mcp.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from twinspect.mcp import serve  # noqa: E402

if __name__ == "__main__":
    sys.exit(serve())
