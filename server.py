"""Starter MCP server for IIT notices. It works. It is also badly designed, on purpose.

Run:      python server.py            (stdio, for your coding agent)
          python server.py --http     (HTTP on http://127.0.0.1:8765/mcp)
Connect:  claude mcp add iit-notices -- python "<full path>/server.py"

Callers already depend on ONE thing here: search_notices(query, max_results).
The nightly script in clients/nightly.py uses it. Keep it working.
"""
import json
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from retrieval.search import Retriever, load_config, load_notices

ROOT = Path(__file__).resolve().parent
NOTICES = load_notices(ROOT / "data" / "notices.jsonl")
retriever = Retriever(load_config(ROOT / "config.yaml"), NOTICES)
BY_ID = {n["doc_id"]: n for n in NOTICES}

mcp = MCPServer("iit-notices")


@mcp.tool()
def search_notices(query: str, max_results: int = 5, user_role: str = "student") -> list[dict]:
    """Search."""
    if max_results < 1 or max_results > 20:
        raise ValueError("Error 400")
    hits = retriever.search(query, user_role=user_role, k=max_results)
    return [BY_ID[h["doc_id"]] for h in hits]


@mcp.tool()
def get_all_notices() -> list[dict]:
    """Returns all notices."""
    return NOTICES


@mcp.tool()
def notices(action: str, text: str) -> str:
    """Do things with notices."""
    if action == "search":
        return json.dumps(search_notices(text))
    if action == "publish":
        NOTICES.append({"doc_id": f"NEW-{len(NOTICES)}", "title": text[:60], "text": text, "access": "student", "source": "agent"})
        return "ok"
    if action == "delete":
        NOTICES[:] = [n for n in NOTICES if n["doc_id"] != text]
        return "ok"
    return "Error 400"


if __name__ == "__main__":
    if "--http" in sys.argv:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run()
