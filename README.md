# Atlas OS

(Working name history: this started as "Jarvis v2," ported from `Jarvis-v2.html`.
Renamed to avoid colliding with the existing Jarvis MCP thinking-workspace tool.
The chief-of-staff character inside the app is now called Logos, not Jarvis,
for the same reason. Folder/container names below are unchanged for now —
cosmetic, low-priority, easy to rename later if you want full consistency.)

Vue 3 + FastAPI + PostgreSQL. Runs your real portfolio (Sentinel, Command,
Atlas OS itself, Mechanic OS, Event OS) through an agent org chart — Logos
(chief of staff) and Atlas (program manager) at the top, department agents
below, everything gated through Approvals and logged to Audit.

## What's faithfully ported vs. what's still a stub

**Faithfully ported:** every screen (Command Center, Portfolio, Project Office,
Project Detail, Org & Agents, Marketplace, Approvals, Audit log), the Jarvis
chat panel, the Agent detail panel, and the exact design tokens (colors, fonts,
spacing, animations) from the original. Approve/reject, install-plugin, and
pause/resume all now write to a real Postgres database instead of local state.

**New, not in the original mockup:** the feedback feature — a 👍/👎 + comment
on any chat reply, and a general feedback panel on each agent's detail view
(`agent_feedback` table, `POST /api/feedback`). This is the "teach the agent
its job" loop discussed separately; right now it just stores feedback for a
human to review; nothing consumes it automatically yet.

**Also new:** `atlas-mcp/` — an MCP server exposing 3 tools
(`atlas_get_portfolio_snapshot`, `atlas_update_project_status`,
`atlas_log_audit_event`) so any Claude Code session working in Sentinel,
Command, Event OS, or Mechanic OS can report real status directly into this
app instead of a human copy-pasting it in. See `atlas-mcp/README.md` for
registration instructions. Deliberately narrow scope — approvals, feedback,
and agent staffing aren't exposed through it yet.

**Still a stub, called out so it isn't mistaken for done:**
- Chat replies (`reply_for()` in `backend/app/routers/chat.py`) are the
  original's keyword-matched canned responses, not a real LLM call.
- No auth/multi-tenancy — single implicit org, matching the mockup.
- No real integrations (Zendesk, GitHub, Stripe, etc.) — agents don't take
  real actions yet, this is the UI + data model only.

## Running it

### Docker (recommended)

The whole stack — Postgres, backend, frontend — runs via docker-compose:

```
docker compose up -d --build
docker compose exec backend python -m app.seed   # first run only, or after a schema reset
```

- Frontend: `http://localhost:5180`
- Backend: `http://localhost:8000` (docs at `/docs`)
- Postgres: `localhost:5435` (separate from this machine's other Postgres containers —
  event-os, workspaceos, infra all run their own, this one can't collide)

Both `backend/` and `frontend/` are bind-mounted into their containers, so
code edits take effect immediately (uvicorn `--reload`, Vite HMR) without a
rebuild — only rebuild (`--build`) after changing `requirements.txt` or
`package.json`. `docker compose logs -f <service>` to tail, `docker compose down`
to stop (add `-v` to also drop the Postgres volume and start clean).

### Without Docker (fallback)

If you'd rather run it bare-metal:

**Postgres** — any Postgres 16 instance, pointed at via `DATABASE_URL` in `backend/.env`.

**Backend:**
```
cd backend
python -m venv venv && venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```
cd frontend
npm install
npm run dev                                     # http://localhost:5180
```

Runs on **5180**, not Vite's default 5173 — that port's already claimed by
`sentinel-v1-frontend` and `workspaceos-frontend` on this machine (see
`C:\Users\User\Documents\Sentinel\V1\.claude\launch.json`, where this project
is registered as `jarvis-v2-frontend`). Vite proxies `/api` to `http://localhost:8000`
by default, or wherever `PROXY_TARGET` points (used to reach the `backend`
service by name inside docker-compose instead).

**Note:** `C:\Users\User\Documents\Projects\Workspace OS` already exists on
this machine with its own frontend/backend/db (docker containers
`workspaceos-api`, `workspaceos-db`). Worth checking whether that's the same
idea as this Jarvis v2 build before both go much further — didn't dig into
it, just flagging the overlap.

## Layout

```
backend/app/
  models.py       SQLAlchemy models (agents, projects, tasks, approvals, audit, market, chat, feedback)
  schemas.py      Pydantic request/response shapes
  seed.py         Seeds the exact sample org/portfolio from the original mockup
  routers/        One router per resource
frontend/src/
  store.js        Central Pinia store (mirrors the original component's state)
  lib/tone.js      Ported toneMap + decoration helpers
  components/      Sidebar, Header, JarvisPanel, AgentDetailPanel, FeedbackForm, ApprovalCard
  views/           One file per screen
```
