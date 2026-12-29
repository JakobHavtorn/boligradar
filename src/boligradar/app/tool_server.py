"""Gives a model the tools about one home, by the protocol MCP on standard input and output.

The program of the model starts it as `boligradar tools`. It opens no network port.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Mapping
from functools import wraps
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from boligradar.app.home_tools import HomeTools, Refused
from boligradar.extraction.harness import Json, ToolServer

SERVER_NAME = "boligradar"
TOOL_NAMES = ("home", "listing_texts", "costs", "registers", "distances", "similar_homes", "household")


class _StrictServer(MCPServer[Any]):
    """Refuses an argument that a tool does not have.

    The library ignores one, so a call for another home would get an answer about this home.
    """

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        known = next((tool.input_schema for tool in await self.list_tools() if tool.name == name), {})
        if others := set(arguments) - set(known.get("properties", {})):
            raise ToolError(f"{name} has no argument {', '.join(sorted(others))}. It is about one home only.")
        return await super().call_tool(name, arguments, context)


def server_of(tools: Mapping[str, Callable[..., Json]]) -> MCPServer[Any]:
    server = _StrictServer(SERVER_NAME, log_level="CRITICAL")
    for name, tool in tools.items():
        server.add_tool(_as_text(tool), name=name, structured_output=False)
    return server


def _as_text(tool: Callable[..., Json]) -> Callable[..., str]:
    @wraps(tool)
    def answer(*args: Any, **given: Any) -> str:
        try:
            return json.dumps(tool(*args, **given), ensure_ascii=False)
        except Refused as reason:
            raise ToolError(str(reason)) from reason
        except ValidationError as error:
            raise ToolError("; ".join(f"{one['loc']}: {one['msg']}" for one in error.errors())) from error

    answer.__annotations__ = tool.__annotations__ | {"return": str}
    return answer


def serve_tools(tools: HomeTools) -> None:
    server_of(tools.all()).run("stdio")


def command_for(
    data: Path, home_id: int, search_id: int, *, is_private_open: bool, is_demo: bool
) -> ToolServer:
    """The command that starts the tools for this home."""
    options = ["--private"] * is_private_open + ["--demo"] * is_demo
    return ToolServer(
        SERVER_NAME,
        # -P keeps the folder where the program runs out of the places that Python loads code from.
        (
            *(sys.executable, "-P", "-m", "boligradar.app.cli", "--data", str(data), "tools"),
            *("--home", str(home_id), "--search", str(search_id), *options),
        ),
        TOOL_NAMES,
    )
