"""Visible checks for the rules in the README. The instructor's hidden tests go further."""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent.parent / "server.py"


def call(tool, args, role="student"):
    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={**os.environ, "NOTICE_ROLE": role})
        async with Client(stdio_client(params)) as c:
            return await c.call_tool(tool, args)
    return asyncio.run(go())


def ids(result):
    text = " ".join(getattr(c, "text", "") for c in result.content)
    return text


def test_old_caller_still_works():
    r = call("search_notices", {"query": "CSE 4115 midterm", "max_results": 3})
    assert not r.is_error
    assert "IIT-2026-117" in ids(r)


def test_student_never_sees_faculty_notices():
    r = call("search_notices", {"query": "question paper submission deadline", "max_results": 10})
    assert "IIT-2026-140" not in ids(r)
