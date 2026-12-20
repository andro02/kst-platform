"""The MCP server: the tools in tools.py, served with the MCP Python SDK (version 2)."""

from __future__ import annotations

import json

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server

from .platform import Platform, PlatformError
from .tools import INSTRUCTIONS, Tools


def _as_mcp(tool) -> types.Tool:
    return types.Tool(
        name=tool.name,
        description=tool.description,
        inputSchema=tool.input_schema,
        annotations=types.ToolAnnotations(
            readOnlyHint=tool.read_only, destructiveHint=False, idempotentHint=tool.read_only, openWorldHint=False,
        ),
    )


def create_server(platform: Platform, *, in_thread: bool = True) -> Server:
    """The server; requests to the platform block, so they run in a worker thread
    (in_thread=False runs them in place, for tests that share one database connection)."""
    tools = Tools(platform)

    async def blocking(function, *args):
        return await anyio.to_thread.run_sync(function, *args) if in_thread else function(*args)

    async def list_tools(ctx, params) -> types.ListToolsResult:
        found = await blocking(tools.all)
        return types.ListToolsResult(tools=[_as_mcp(t) for t in found])

    async def call_tool(ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        try:
            answer = await blocking(tools.call, params.name, dict(params.arguments or {}))
        except PlatformError as error:
            message = str(error)
            if error.problems:
                message += "\n" + "\n".join(f"- {problem}" for problem in error.problems)
            return types.CallToolResult(content=[types.TextContent(type="text", text=message)], isError=True)
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=json.dumps(answer, ensure_ascii=False))],
            structuredContent=answer,
        )

    return Server(
        "kst-platform",
        version="0.1.0",
        title="KST platform",
        instructions=INSTRUCTIONS,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )
