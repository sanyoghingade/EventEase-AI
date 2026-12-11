"""
End-to-end verification script for the Python MCP Server using official mcp stdio_client.
Spawns app/mcp/server.py, discovers tools, invokes read tools, tests permission guard on
create_event, and verifies authorized creation against a temporary test DB.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db
from app.models import Event, EventCategory, User


def _prepare_temp_db(db_path: Path) -> int:
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    from datetime import date, time

    app = create_app("development")
    with app.app_context():
        db.create_all()
        admin = User(full_name="MCP Admin", email="mcp-admin@jdcoem.ac.in", role="admin")
        admin.set_password("Admin@123")
        cat = EventCategory(name="AI & ML", slug="ai-ml")
        db.session.add_all([admin, cat])
        db.session.flush()
        ev = Event(
            title="MCP Seed Workshop",
            description="Sample workshop for MCP verification",
            category_id=cat.id,
            location="CSE Lab 302",
            event_date=date(2026, 12, 25),
            start_time=time(10, 0),
            capacity=40,
            status="upcoming",
            tags="MCP, AI",
            created_by=admin.id,
        )
        db.session.add(ev)
        db.session.commit()
        cat_id = cat.id
        db.engine.dispose()
        return cat_id


async def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_file = Path(tmpdir) / "mcp_test.db"
        cat_id = _prepare_temp_db(db_file)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
        env["MCP_ADMIN_TOKEN"] = "verify-mcp-secret"
        env["N8N_ENABLED"] = "false"

        server_params = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT_DIR / "app" / "mcp" / "server.py")],
            env=env,
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools_resp = await session.list_tools()
                tool_names = sorted(t.name for t in tools_resp.tools)
                print("Discovered MCP Tools:", tool_names)
                assert set(tool_names) >= {
                    "list_events",
                    "get_event_details",
                    "search_events",
                    "get_registration_count",
                    "create_event",
                }

                r_list = await session.call_tool("list_events", {"status": "upcoming"})
                list_data = json.loads(r_list.content[0].text)
                print("list_events total:", list_data["total"])
                assert list_data["total"] == 1

                ev_id = list_data["events"][0]["id"]
                r_detail = await session.call_tool("get_event_details", {"event_id": ev_id})
                assert json.loads(r_detail.content[0].text)["event"]["title"] == "MCP Seed Workshop"

                r_count = await session.call_tool("get_registration_count", {"event_id": ev_id})
                assert json.loads(r_count.content[0].text)["available_seats"] == 40

                r_search = await session.call_tool("search_events", {"query": "MCP"})
                assert json.loads(r_search.content[0].text)["total"] == 1

                # Unauthorized create_event must fail
                r_unauth = await session.call_tool(
                    "create_event",
                    {
                        "title": "Blocked Event",
                        "description": "Should fail",
                        "location": "Lab",
                        "event_date": "2026-12-30",
                        "start_time": "10:00",
                        "category_id": cat_id,
                        "admin_token": "wrong-token",
                    },
                )
                unauth_data = json.loads(r_unauth.content[0].text)
                print("Unauthorized create_event:", unauth_data)
                assert unauth_data["authorized"] is False

                # Authorized create_event must succeed
                r_auth = await session.call_tool(
                    "create_event",
                    {
                        "title": "MCP Created Event",
                        "description": "Created cleanly via MCP tool",
                        "location": "Seminar Hall",
                        "event_date": "2026-12-30",
                        "start_time": "14:00",
                        "category_id": cat_id,
                        "capacity": 75,
                        "admin_token": "verify-mcp-secret",
                    },
                )
                auth_data = json.loads(r_auth.content[0].text)
                print("Authorized create_event:", auth_data["created"], auth_data["event"]["title"])
                assert auth_data["created"] is True

        print("ALL MCP SERVER STDIO TESTS PASSED.")


if __name__ == "__main__":
    asyncio.run(main())
