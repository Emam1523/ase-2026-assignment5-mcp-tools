"""Start the real server over stdio, the way the nightly script does, and call it."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server.py"
BUDGET_CHARS = 500 * 4  # card: 500 tokens per result, 4 characters = 1 token
RAW = {n["doc_id"]: n for n in map(json.loads, (ROOT / "data" / "notices.jsonl").read_text(encoding="utf-8").splitlines())}


def run(use, role="student", audit_log=None):
    """Open one session and return `await use(client)`. role=None or audit_log="" leaves that variable unset."""
    env = {}
    if role is not None:
        env["NOTICE_ROLE"] = role
    if audit_log is None:
        audit_log = Path(tempfile.gettempdir()) / f"notice-tests-{os.getpid()}.log"
    if audit_log != "":
        env["AUDIT_LOG"] = str(audit_log)

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
        async with Client(stdio_client(params)) as c:
            return await use(c)
    return asyncio.run(go())


def call_all(calls, **kw):
    """Make several calls in one session (starting a server is the slow part)."""
    async def use(c):
        return [await c.call_tool(tool, args) for tool, args in calls]
    return run(use, **kw)


def call(tool, args, **kw):
    return call_all([(tool, args)], **kw)[0]


def text(result):
    return "\n".join(c.text for c in result.content)


def notices(result):
    assert not result.is_error, text(result)
    return [json.loads(c.text) for c in result.content]
