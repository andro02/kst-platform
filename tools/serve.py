#!/usr/bin/env python3
"""Serves a tool to the KST platform: describes its analyses and runs them.

    python3 serve.py [tool.json]

A tool is a folder with this file, a `tool.json` and one script per analysis. The
script can be in any language: it is started as

    <command from tool.json> <input.json> <output.json>

and writes {"status": "ok", "result": {...}, "environment": {...}} or
{"status": "error", "error": "..."}. Nothing here depends on the platform, and only
Python's standard library is used, so the file can be copied into any image.

    GET  /describe   what the tool offers (tool.json without the commands)
    POST /run        {"analysis": "<id>", "payload": {...}} -> what the script wrote

See tools/README.md. The port is PORT, 9000 if not set.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROTOCOL = 1
MAX_BODY = 100 * 1024 * 1024


class Tool:
    def __init__(self, path: Path) -> None:
        self.folder = path.resolve().parent
        self.described = json.loads(path.read_text(encoding="utf-8"))
        self.commands = {a["id"]: a.pop("command") for a in self.described["analyses"]}
        for command in self.commands.values():
            if command[0] == "python3":
                command[0] = sys.executable      # this Python has the packages; Windows has no python3
        self.timeout = self.described.pop("timeout", 600)
        self.described["protocol"] = PROTOCOL
        self.slots = threading.Semaphore(int(os.environ.get("MAX_RUNS", "2")))     # scripts running at once

    def run(self, analysis: str, payload: dict) -> dict:
        command = self.commands[analysis]
        with self.slots, tempfile.TemporaryDirectory(prefix="tool-") as work:
            given, written = Path(work) / "input.json", Path(work) / "output.json"
            given.write_text(json.dumps(payload), encoding="utf-8")
            try:
                done = subprocess.run([*command, str(given), str(written)], cwd=self.folder, capture_output=True,
                                      text=True, errors="replace", timeout=self.timeout)
            except subprocess.TimeoutExpired:
                return {"status": "error", "error": f"did not finish within {self.timeout} s"}
            except OSError as error:
                return {"status": "error", "error": f"could not be started: {error}"}
            if not written.is_file():
                return {"status": "error", "error": f"stopped without a result: {done.stderr.strip()[-2000:]}"}
            try:
                return json.loads(written.read_text(encoding="utf-8"))
            except ValueError as error:
                return {"status": "error", "error": f"wrote something that is not JSON: {error}"}


def handler(tool: Tool) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status: int, body: dict) -> None:
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/describe":
                self.answer(200, tool.described)
            else:
                self.answer(404, {"error": "GET /describe or POST /run"})

        def do_POST(self) -> None:
            if self.path != "/run":
                return self.answer(404, {"error": "GET /describe or POST /run"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self.answer(413, {"error": "the request is too large"})
            try:
                body = json.loads(self.rfile.read(length))
                analysis, payload = body["analysis"], body["payload"]
            except (ValueError, KeyError, TypeError):
                return self.answer(400, {"error": "send {\"analysis\": id, \"payload\": {...}}"})
            if analysis not in tool.commands:
                return self.answer(404, {"error": f"this tool has no analysis {analysis}"})
            self.answer(200, tool.run(analysis, payload))

    return Handler


def main() -> None:
    tool = Tool(Path(sys.argv[1] if len(sys.argv) > 1 else "tool.json"))
    port = int(os.environ.get("PORT", "9000"))
    print(f"{tool.described['name']}: {', '.join(tool.commands)} on port {port}", flush=True)
    ThreadingHTTPServer(("", port), handler(tool)).serve_forever()


if __name__ == "__main__":
    main()
