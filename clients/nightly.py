"""The nightly script: a caller written for the STARTER server. It cannot be updated.

    python clients/nightly.py            # starts server.py over stdio and calls it
"""
import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent.parent / "server.py"


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={"NOTICE_ROLE": "student"})
    async with Client(stdio_client(params)) as c:
        r = await c.call_tool("search_notices", {"query": "CSE 4115 midterm", "max_results": 3})
        assert not r.is_error, r.content[0].text
        print("nightly script OK:", r.content[0].text[:120])


if __name__ == "__main__":
    asyncio.run(main())
