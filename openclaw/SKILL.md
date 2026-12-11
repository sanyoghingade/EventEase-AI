---
name: smart-event-assistant
description: OpenClaw skill for managing and querying JDCOEM Smart AI-Powered Event Management System via MCP tools.
version: 1.0.0
---

# Smart Event Assistant (OpenClaw Skill)

## Purpose
Allows an OpenClaw agent to safely inspect upcoming campus events, check remaining seat capacity, search events by topic, and (only when explicitly authorized with `MCP_ADMIN_TOKEN`) create new events.

## Permitted MCP Tools
- `list_events(status, category_id)` — Read-only event listing.
- `get_event_details(event_id)` — Read-only event detail lookup.
- `search_events(query)` — Read-only keyword search.
- `get_registration_count(event_id)` — Read-only capacity and seat availability check.
- `create_event(...)` — Admin-only write tool; MUST pass `MCP_ADMIN_TOKEN` from environment.

## Safety & Guardrails
1. Never expose `MCP_ADMIN_TOKEN`, `JWT_SECRET_KEY`, or user passwords in agent responses.
2. Always confirm seat availability via `get_registration_count` before advising a student to register.
3. Do not invoke `create_event` unless the operator explicitly requests event creation and supplies admin authorization.
