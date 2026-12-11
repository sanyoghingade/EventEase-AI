# OpenClaw Agent Integration Guide

This folder configures an OpenClaw agent (`jdcoem-event-assistant`) to interact with the **Smart AI-Powered Event Management System** via the Python MCP server (`app/mcp/server.py`).

## Files
- `SKILL.md` — OpenClaw skill prompt, tool allowlist, and permission guardrails.
- `openclaw.json` — OpenClaw MCP server binding pointing to `app/mcp/server.py`.
- `event_assistant_agent.py` — Executable OpenClaw tool-calling workflow connecting to the MCP server over `stdio`.

## Configuration & Execution
1. Ensure database is seeded (`python scripts/seed_db.py`) and `.env` is configured (`MCP_ADMIN_TOKEN=...`).
2. Run the local OpenClaw agent workflow directly:
   ```powershell
   .\venv\Scripts\python.exe openclaw\event_assistant_agent.py "Find upcoming AI events and check seat availability"
   ```
3. To register with an external OpenClaw gateway installation:
   - Copy `openclaw/SKILL.md` into your OpenClaw skills directory (`~/.openclaw/skills/smart-event-assistant/SKILL.md`).
   - Merge `openclaw/openclaw.json` `mcpServers` into your OpenClaw configuration.

## Verification Status
- **Python MCP Server + OpenClaw Tool-Calling Workflow**: Verified locally over stdio JSON-RPC (`scripts/test_mcp.py` and `openclaw/event_assistant_agent.py`).
- **External OpenClaw CLI Daemon**: Pending installation of OpenClaw CLI on host machine.
