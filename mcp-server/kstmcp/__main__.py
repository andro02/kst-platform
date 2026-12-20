"""Start the MCP server for the KST platform.

    KST_PLATFORM_URL=http://localhost:8000 KST_PLATFORM_TOKEN=<key> python -m kstmcp
    python -m kstmcp --describe        # print every tool's description and input schema as JSON
    python -m kstmcp --describe --local   # the same from the installed core, without a platform

The key is made on the platform's Account page; the server acts as that
person. The server speaks MCP over stdio, the way desktop AI assistants
start local servers.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .platform import Platform, PlatformError


def local_platform() -> Platform:
    """A platform whose catalogue comes from the installed core; only for describing the tools."""
    from ksplatform import catalogue

    def send(method, path, body, headers):
        if path != "/api/catalogue":
            raise PlatformError("Only the catalogue is available locally.")
        return 200, json.dumps({"categories": catalogue()}).encode()

    return Platform("http://localhost:8000", "", send=send)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kstmcp", description=__doc__.split("\n\n")[0])
    parser.add_argument("--describe", action="store_true", help="print the tools as JSON and exit")
    parser.add_argument("--local", action="store_true",
                        help="with --describe: take the catalogue from the installed core (ksplatform)")
    args = parser.parse_args(argv)

    url = os.environ.get("KST_PLATFORM_URL", "http://localhost:8000")
    token = os.environ.get("KST_PLATFORM_TOKEN", "")
    platform = Platform(url, token)

    if args.describe:
        from .tools import Tools, describe

        try:
            tools = Tools(local_platform() if args.local else platform).all()   # the catalogue needs no key
        except PlatformError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        print(json.dumps(describe(tools), indent=2, ensure_ascii=False))
        return 0

    if not token:
        print("Error: set KST_PLATFORM_TOKEN to a key from the platform's Account page.", file=sys.stderr)
        return 1

    import anyio
    from mcp.server.stdio import stdio_server

    from .server import create_server

    async def serve() -> None:
        server = create_server(platform)
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    anyio.run(serve)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
