# atlas_mcp

MCP server exposing Atlas OS's portfolio to any Claude Code session, so a
project (Sentinel, Command, Event OS, Mechanic OS) can report real status
directly into Atlas OS instead of a human copy-pasting it.

Three tools, deliberately narrow scope — see `server.py` docstrings for full
detail:

- `atlas_get_portfolio_snapshot` — read one or all projects (read-only)
- `atlas_update_project_status` — partial update (phase/pct/done/total/blocked/pm_note), auto-logs to the audit trail
- `atlas_log_audit_event` — record anything audit-worthy that isn't a project field change

Not exposed yet: approvals, feedback, agent staffing — add those when an
agent that needs more than status-reporting access actually gets built.

## Setup

```
cd atlas-mcp
python -m venv venv && venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

Requires the Atlas OS backend running (`uvicorn app.main:app` in `../backend`,
default `http://localhost:8000`). Override with the `ATLAS_API_URL` env var
if it's running elsewhere.

## Registering it in another project (Sentinel, Command, Event OS, Mechanic OS)

From inside that project's directory, register the server so its own Claude
Code sessions can call it:

```
claude mcp add atlas -- "C:\Users\User\Documents\Projects\Jarvis-v2\atlas-mcp\venv\Scripts\python.exe" "C:\Users\User\Documents\Projects\Jarvis-v2\atlas-mcp\server.py"
```

Or add directly to that project's `.mcp.json`:

```json
{
  "mcpServers": {
    "atlas": {
      "command": "C:\\Users\\User\\Documents\\Projects\\Jarvis-v2\\atlas-mcp\\venv\\Scripts\\python.exe",
      "args": ["C:\\Users\\User\\Documents\\Projects\\Jarvis-v2\\atlas-mcp\\server.py"]
    }
  }
}
```

Once registered, a Claude Code session in that project can call
`atlas_update_project_status` directly — e.g. at the end of a work session:
"report today's progress to Atlas OS."
