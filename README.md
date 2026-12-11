# Smart AI-Powered Event Management System

Full-stack campus event management platform built with **Flask**, **SQLAlchemy**, **Bootstrap 5**, **Chart.js**, **FAISS RAG**, **n8n**, **MCP**, and **OpenClaw** for **JD College of Engineering and Management, Nagpur** (JD CAP Winter School 2026 – Activity 1).

---

## Key Features

- **Authentication & RBAC**: User registration, login/logout, password hashing (`Werkzeug`), profile & interest management, and `admin` / `user` role protection via JWT.
- **Event Management**: Full CRUD, categories, search & filter (keyword, category, status, date range), image uploads, and capacity tracking.
- **Transactional Registrations**: One-click event registration & cancellation, duplicate booking prevention, full-capacity enforcement, and unique confirmation codes (`JDEMS-XXXX-YYYYY`).
- **AI Event Assistant**: Event description & tag generator, TF-IDF interest-based event recommendations, and event planning chat supporting Gemini, Groq, OpenAI, Ollama, or local Demo Mode when no API key is configured.
- **RAG Document Chatbot**: Upload `.pdf`, `.txt`, or `.md` event brochures, extract & chunk text, index vectors in **FAISS**, and answer questions with source chunk citations.
- **Admin Analytics Dashboard**: Live KPIs, Chart.js doughnut & bar visualizations, and management tables for events, users, and registrations.
- **Automation & Agent Tools**:
  - **n8n**: 4 importable workflow JSONs (`n8n_workflows/`) triggered by Flask webhooks.
  - **MCP Server**: Python `MCPServer` (`app/mcp/server.py`) exposing 5 validated tools with `MCP_ADMIN_TOKEN` permission checks.
  - **OpenClaw**: Skill specification and tool-calling workflow (`openclaw/`).

---

## Project Structure

```text
├── app/
│   ├── ai/             # LLM client, AI assistant, FAISS RAG engine
│   ├── mcp/            # Python MCP server (stdio transport)
│   ├── models/         # SQLAlchemy ORM models (7 tables)
│   ├── routes/         # REST API & page blueprints
│   ├── services/       # Business logic & webhook dispatcher
│   ├── static/         # CSS, client JS modules, uploads
│   ├── templates/      # Jinja2 HTML pages
│   └── utils/          # Validators, RBAC decorators, error handlers
├── n8n_workflows/      # 4 exportable n8n workflow JSONs
├── openclaw/           # OpenClaw SKILL.md, config, and agent runner
├── rag_documents/      # Sample event guidelines document
├── scripts/            # seed_db.py, test_mcp.py, test_webhooks.py
├── tests/              # Automated Pytest suite (16 test cases)
├── .github/workflows/  # GitHub Actions CI pipeline
├── config.py
├── run.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── render.yaml
```

---

## Local Setup

1. **Create and activate a virtual environment**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Configure environment variables**
   ```powershell
   Copy-Item .env.example .env
   ```
   Update `SECRET_KEY`, `JWT_SECRET_KEY`, and `MCP_ADMIN_TOKEN` in `.env`. Optionally add `GEMINI_API_KEY` (or `GROQ_API_KEY` / `OPENAI_API_KEY`) to enable live LLM responses; leave blank to run in Demo Mode.

3. **Initialize & seed the database**
   ```powershell
   .\venv\Scripts\python.exe scripts\seed_db.py
   ```
   Seeded accounts for local testing:
   - **Admin**: `admin@jdcoem.ac.in` / `Admin@123`
   - **Student**: `student@jdcoem.ac.in` / `Student@123`

4. **Start the application**
   ```powershell
   .\venv\Scripts\python.exe run.py
   ```
   Open `http://127.0.0.1:5000`.

---

## Database Schema Overview

- `users` (1) ──< (M) `registrations` (M) >── (1) `events`
- `event_categories` (1) ──< (M) `events`
- `users` (1) ──< (M) `events` (`created_by`)
- `uploaded_documents` (1) ──< (M) `document_chunks`
- `users` (1) ──< (M) `ai_conversations`

---

## REST API Endpoints

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/profile` |
| Events | `GET /api/categories`, `POST /api/categories`, `GET /api/events`, `GET /api/events/<id>`, `POST /api/events`, `PUT /api/events/<id>`, `DELETE /api/events/<id>`, `GET /api/events/<id>/attendees` |
| Registrations | `POST /api/events/<id>/register`, `DELETE /api/registrations/<id>`, `GET /api/my-registrations` |
| AI Assistant | `GET /api/ai/status`, `POST /api/ai/generate-description`, `POST /api/ai/suggest-tags`, `POST /api/ai/recommend-events`, `POST /api/ai/chat` |
| RAG Chatbot | `POST /api/rag/upload`, `GET /api/rag/documents`, `DELETE /api/rag/documents/<id>`, `POST /api/rag/chat` |
| Admin | `GET /api/admin/dashboard`, `GET /api/admin/analytics`, `GET /api/admin/users`, `PATCH /api/admin/users/<id>`, `GET /api/admin/registrations` |

---

## Running Tests & Verification Scripts

```powershell
# Run all 16 automated Pytest cases
.\venv\Scripts\python.exe -m pytest -v

# Verify MCP Server stdio tools & token permissions
.\venv\Scripts\python.exe scripts\test_mcp.py

# Verify n8n webhook payloads locally
.\venv\Scripts\python.exe scripts\test_webhooks.py

# Run OpenClaw agent workflow via MCP
.\venv\Scripts\python.exe openclaw\event_assistant_agent.py "Find upcoming AI events and check seat availability"
```

---

## Docker & Render Deployment

- **Docker Compose** (Flask + PostgreSQL + n8n):
  ```powershell
  docker compose up --build
  ```
- **Render**: Connect your GitHub repository on [render.com](https://render.com) using `render.yaml` (`gunicorn` + managed PostgreSQL).
