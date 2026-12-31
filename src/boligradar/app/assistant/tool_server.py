"""Gives a model the tools by the protocol MCP on standard input and output.

The program of the model starts it as `boligradar tools`. It opens no network port.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from boligradar.app.assistant.home_tools import Refused, Shown, Tools
from boligradar.app.storage.exchange_store import About
from boligradar.extraction.harness import Json, ToolServer

SERVER_NAME = "boligradar"


class _StrictServer(MCPServer[Any]):
    """Refuses an argument that a tool does not have.

    The library ignores one, so a call for another home would get an answer about this home.
    """

    def __init__(self, scope: str) -> None:
        super().__init__(SERVER_NAME, log_level="CRITICAL")
        self._scope = scope

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        known = next((tool.input_schema for tool in await self.list_tools() if tool.name == name), {})
        if others := set(arguments) - set(known.get("properties", {})):
            raise ToolError(f"{name} has no argument {', '.join(sorted(others))}. {self._scope}")
        return await super().call_tool(name, arguments, context)


def serve_tools(tools: Tools) -> None:
    server = _StrictServer(tools.SCOPE)
    for name, tool in tools.all().items():
        server.add_tool(_as_blocks(tool), name=name, structured_output=False)
    server.run("stdio")


def _as_blocks(tool: Callable[..., Json | Shown]) -> Callable[..., list[str | Image]]:
    """One text, and then the pictures in the order that the text names them."""

    @wraps(tool)
    def answer(*args: Any, **given: Any) -> list[str | Image]:
        try:
            found = tool(*args, **given)
            said, pictures = found.look() if isinstance(found, Shown) else (found, [])
            images = [Image(data=one.data, format=one.media_type.removeprefix("image/")) for one in pictures]
            return [json.dumps(said, ensure_ascii=False), *images]
        except Refused as reason:
            raise ToolError(str(reason)) from reason
        except ValidationError as error:
            raise ToolError("; ".join(f"{one['loc']}: {one['msg']}" for one in error.errors())) from error

    answer.__annotations__ = tool.__annotations__ | {"return": list[str | Image]}
    return answer


def command_for(
    data: Path, about: About, tools: tuple[str, ...], *, is_private_open: bool, is_demo: bool
) -> ToolServer:
    """The command that starts the tools with these names."""
    options = [] if about.search_id is None else ["--search", str(about.search_id)]
    options += [] if about.home_id is None else ["--home", str(about.home_id)]
    options += ["--private"] * is_private_open + ["--demo"] * is_demo
    return ToolServer(
        SERVER_NAME,
        # -P keeps the folder where the program runs out of the places that Python loads code from.
        (
            *(sys.executable, "-P", "-m", "boligradar.app.cli", "--data", str(data), "tools"),
            *options,
        ),
        tools,
    )
