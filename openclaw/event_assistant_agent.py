"""
Practical OpenClaw-style Event Management Agent Runner.
Connects to our MCP Server (app/mcp/server.py) over stdio, discovers tools,
executes permitted tool workflows for natural-language tasks, and prints an
auditable execution trace.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


async def run_openclaw_workflow(user_goal: str) -> dict:
    """Execute an OpenClaw agent workflow over the EventPulse MCP Server."""
    env = os.environ.copy()
    env.setdefault("FLASK_ENV", "development")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT_DIR / "app" / "mcp" / "server.py")],
        env=env,
    )

    trace = []
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [t.name for t in (await session.list_tools()).tools]
            trace.append({"step": "discover_tools", "tools": tools})

            goal_lower = user_goal.lower()
            if "search" in goal_lower or "ai" in goal_lower or "rag" in goal_lower:
                keyword = "AI" if "ai" in goal_lower else ("RAG" if "rag" in goal_lower else "Workshop")
                search_res = await session.call_tool("search_events", {"query": keyword})
                events_payload = json.loads(search_res.content[0].text)
                trace.append({"step": "call_tool:search_events", "query": keyword, "count": events_payload["total"]})
                matched = events_payload.get("events", [])
            else:
                list_res = await session.call_tool("list_events", {"status": "upcoming"})
                events_payload = json.loads(list_res.content[0].text)
                trace.append({"step": "call_tool:list_events", "count": events_payload["total"]})
                matched = events_payload.get("events", [])

            seat_reports = []
            for ev in matched[:3]:
                cnt_res = await session.call_tool("get_registration_count", {"event_id": ev["id"]})
                cnt_data = json.loads(cnt_res.content[0].text)
                trace.append({"step": "call_tool:get_registration_count", "event_id": ev["id"]})
                seat_reports.append(cnt_data)

            summary_lines = [
                f"- {item['title']}: {item['available_seats']}/{item['capacity']} seats available"
                for item in seat_reports
            ]
            answer = (
                f"OpenClaw Agent Goal: {user_goal}\n"
                f"Permitted Tools Used: {len(trace) - 1} MCP tool call(s)\n"
                + ("\n".join(summary_lines) if summary_lines else "No matching events found.")
            )
            return {"answer": answer, "trace": trace, "seat_reports": seat_reports}


if __name__ == "__main__":
    goal = " ".join(sys.argv[1:]) or "Find upcoming AI events and check seat availability"
    result = asyncio.run(run_openclaw_workflow(goal))
    print(result["answer"])
    print("\nExecution Trace:")
    print(json.dumps(result["trace"], indent=2))
