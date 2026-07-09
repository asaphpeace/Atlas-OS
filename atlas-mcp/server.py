#!/usr/bin/env python3
"""MCP server for Atlas OS.

Lets any Claude Code session (Sentinel, Command, Event OS, Mechanic OS, or
Atlas OS itself) report real status directly into the running Atlas OS app
instead of a human copy-pasting numbers by hand. Thin wrapper over Atlas OS's
existing FastAPI backend — no business logic lives here, it all stays in the
backend so there's one source of truth.

Scope is deliberately narrow: read the portfolio, update a project's status,
log an audit event. Approvals, feedback, and agent staffing aren't exposed
here yet — add them when an agent that needs more than status-reporting
access actually gets built, not before.
"""
import json
import os
from enum import Enum
from typing import Optional

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field

mcp = FastMCP("atlas_mcp")

API_BASE_URL = os.environ.get("ATLAS_API_URL", "http://localhost:8000/api")

VALID_PHASES = ("idea", "definition", "build", "launch", "operate")


class ResponseFormat(str, Enum):
    """Output format for tool responses."""
    MARKDOWN = "markdown"
    JSON = "json"


# ---------------------------------------------------------------------------
# Shared utilities
# ---------------------------------------------------------------------------

async def _request(method: str, path: str, **kwargs) -> dict:
    """Reusable async HTTP call against the Atlas OS backend."""
    async with httpx.AsyncClient() as client:
        response = await client.request(method, f"{API_BASE_URL}{path}", timeout=15.0, **kwargs)
        response.raise_for_status()
        return response.json()


def _handle_api_error(e: Exception, project_id: Optional[str] = None) -> str:
    """Consistent, actionable error formatting across all tools."""
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        if status == 404:
            hint = f" '{project_id}'" if project_id else ""
            return (f"Error: project{hint} not found. Call atlas_get_portfolio_snapshot "
                     "with no project_id to see valid ids.")
        if status == 400:
            try:
                detail = e.response.json().get("detail", "bad request")
            except ValueError:
                detail = "bad request"
            return f"Error: {detail}"
        return f"Error: Atlas OS API returned status {status}."
    if isinstance(e, httpx.ConnectError):
        return ("Error: could not reach Atlas OS at " + API_BASE_URL + ". "
                "Is the backend running (`uvicorn app.main:app`)?")
    if isinstance(e, httpx.TimeoutException):
        return "Error: request to Atlas OS timed out. Try again."
    return f"Error: unexpected error ({type(e).__name__}): {e}"


def _format_project_markdown(p: dict) -> str:
    lines = [f"## {p['name']} ({p['id']})", f"- **Phase**: {p['phase']} · **Completion**: {p['pct']}%"]
    lines.append(f"- **Tasks**: {p['done']}/{p['total']} done · {p['blocked']} blocked")
    if p.get("pm_note"):
        lines.append(f"- **Note**: {p['pm_note']}")
    lines.append(f"- **Last updated**: {p['updated_at']}")
    return "\n".join(lines)


def _format_briefing_markdown(b: dict) -> str:
    lines = [
        f"# {b['name']} briefing ({b['id']})",
        f"**Phase**: {b['phase']} · **Completion**: {b['pct']}% · "
        f"**Tasks**: {b['done']}/{b['total']} done, {b['blocked']} blocked",
        f"**Last updated**: {b['updated_at']}",
        "",
        f"## Charter\n{b['charter_objective'] or '(none recorded)'}",
        "",
        f"## Current status\n{b['pm_note'] or '(no status note yet)'}",
    ]

    if b["staff"]:
        lines.append("\n## Staff\n" + "\n".join(f"- {s['name']} ({s['role']})" for s in b["staff"]))
    else:
        lines.append("\n## Staff\nNone assigned yet.")

    for label, key in (("Doing", "tasks_doing"), ("Todo", "tasks_todo"), ("Done", "tasks_done")):
        tasks = b[key]
        if tasks:
            lines.append(f"\n## {label} ({len(tasks)})\n" + "\n".join(
                f"- {t['title']}" + (" [BLOCKED]" if t["blocked"] else "") for t in tasks
            ))

    if b["risks"]:
        lines.append("\n## Risks\n" + "\n".join(f"- [{r['severity']}] {r['title']}" for r in b["risks"]))

    if b["open_approvals"]:
        lines.append("\n## Open approvals — waiting on a human\n" + "\n".join(
            f"- {a['title']}: {a['justification']}" for a in b["open_approvals"]
        ))

    if b["notes"]:
        lines.append("\n## Reference docs\n" + "\n".join(
            f"- **{n['title']}** ({n['category']}, {n['created_at']})" for n in b["notes"]
        ))

    if b["recent_audit"]:
        lines.append("\n## Recent activity\n" + "\n".join(f"- {a['text']}" for a in b["recent_audit"][:10]))

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------

class GetPortfolioSnapshotInput(BaseModel):
    """Input for reading the current portfolio state."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project_id: Optional[str] = Field(
        default=None,
        description="Restrict to one project (e.g. 'sentinel', 'command', 'atlas-os', "
                    "'mechanic-os', 'event-os'). Omit to get every project in the portfolio.",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="'markdown' for a human-readable summary, 'json' for structured data to process further.",
    )


class UpdateProjectStatusInput(BaseModel):
    """Input for a partial status update to one project. Only send fields that changed."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project_id: str = Field(..., description="The project to update, e.g. 'sentinel'.", min_length=1)
    phase: Optional[str] = Field(
        default=None, description=f"One of: {', '.join(VALID_PHASES)}.",
    )
    pct: Optional[int] = Field(default=None, description="Overall completion percentage.", ge=0, le=100)
    done: Optional[int] = Field(default=None, description="Number of tasks completed.", ge=0)
    total: Optional[int] = Field(default=None, description="Total known tasks.", ge=0)
    blocked: Optional[int] = Field(default=None, description="Number of currently blocked tasks.", ge=0)
    pm_note: Optional[str] = Field(
        default=None, description="Free-text status note — usually the most useful field to fill in.",
        max_length=2000,
    )


class GetProjectBriefingInput(BaseModel):
    """Input for the full agent-ready briefing on one project."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project_id: str = Field(..., description="The project to brief on, e.g. 'sentinel'.", min_length=1)
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="'markdown' for a human/agent-readable briefing, 'json' for structured data to process further.",
    )


class LogAuditEventInput(BaseModel):
    """Input for recording something audit-worthy that isn't a project status change."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(..., description="What happened, in one sentence.", min_length=1, max_length=500)
    agent_id: Optional[str] = Field(
        default=None,
        description="Omit for a human/session self-report. Only set this if a specific installed "
                    "Atlas OS agent (e.g. 'sec') is the one being logged.",
    )
    tag: str = Field(default="self-report", description="Short label shown on the audit entry.")
    tone: str = Field(default="org", description="Color tone for the UI: org|work|grn|amber|red|blue|mut.")


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool(
    name="atlas_get_portfolio_snapshot",
    annotations={
        "title": "Get Atlas OS Portfolio Snapshot",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def atlas_get_portfolio_snapshot(params: GetPortfolioSnapshotInput) -> str:
    """Read the current state of one or all projects in the Atlas OS portfolio.

    Use this before atlas_update_project_status to see what's already recorded
    (phase, pct, last update time) so you don't overwrite a more recent status
    with stale information, and so you know what fields actually need changing.

    Args:
        params (GetPortfolioSnapshotInput): project_id (optional, restricts to
            one project) and response_format ('markdown' or 'json').

    Returns:
        str: Markdown summary, or JSON with schema:
        {
            "projects": [
                {
                    "id": str, "name": str, "phase": str, "pct": int,
                    "done": int, "total": int, "blocked": int,
                    "pm_note": str, "charter_objective": str,
                    "updated_at": str (ISO timestamp), "staff_ids": [str]
                }
            ]
        }

    Examples:
        - "What's the status of Sentinel?" -> project_id="sentinel"
        - "Give me the whole portfolio" -> project_id=None

    Error Handling:
        - Unknown project_id returns "Error: project 'x' not found..." with a hint
          to call this tool without project_id to see valid ids.
    """
    try:
        if params.project_id:
            data = await _request("GET", f"/projects/{params.project_id}")
            projects = [data]
        else:
            projects = await _request("GET", "/projects")

        if params.response_format == ResponseFormat.JSON:
            return json.dumps({"projects": projects}, indent=2)

        return "\n\n".join(_format_project_markdown(p) for p in projects) or "No projects found."
    except Exception as e:
        return _handle_api_error(e, params.project_id)


@mcp.tool(
    name="atlas_update_project_status",
    annotations={
        "title": "Update Atlas OS Project Status",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def atlas_update_project_status(params: UpdateProjectStatusInput) -> str:
    """Report a real status update for one project — the core "send info directly" tool.

    Only include fields that actually changed; omitted fields are left as-is
    (partial update, not a full overwrite). Automatically logs an audit entry
    describing exactly which fields changed, so every update is traceable in
    Atlas OS's own audit trail without a separate call.

    Args:
        params (UpdateProjectStatusInput): project_id (required) plus any of
            phase, pct, done, total, blocked, pm_note (all optional — send
            only what changed).

    Returns:
        str: JSON of the full updated project record, so you can confirm what
        landed:
        {
            "id": str, "name": str, "phase": str, "pct": int,
            "done": int, "total": int, "blocked": int, "pm_note": str,
            "updated_at": str (ISO timestamp)
        }

    Examples:
        - "Sentinel shipped the billing dunning feature, mark it 40% done" ->
          project_id="sentinel", pct=40, pm_note="Shipped billing dunning..."
        - "Event OS moved into Launch phase" -> project_id="event-os", phase="launch"

    Error Handling:
        - Unknown project_id: "Error: project 'x' not found..."
        - No fields provided: "Error: No fields provided to update"
        - Invalid phase/pct/etc are rejected by input validation before the
          request is even sent.
    """
    if params.phase and params.phase not in VALID_PHASES:
        return f"Error: phase must be one of {', '.join(VALID_PHASES)}, got '{params.phase}'."

    body = params.model_dump(exclude={"project_id"}, exclude_none=True)
    if not body:
        return "Error: no fields provided to update. Set at least one of phase/pct/done/total/blocked/pm_note."

    try:
        data = await _request("PATCH", f"/projects/{params.project_id}", json=body)
        return json.dumps(data, indent=2)
    except Exception as e:
        return _handle_api_error(e, params.project_id)


@mcp.tool(
    name="atlas_get_project_briefing",
    annotations={
        "title": "Get Atlas OS Project Briefing",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def atlas_get_project_briefing(params: GetProjectBriefingInput) -> str:
    """Get everything needed to act or answer a status question on one project:
    charter, current status note, staff, tasks grouped by todo/doing/done,
    risks, open approvals awaiting a human decision, reference docs (e.g. a
    marketing plan), and recent audit history — in one call instead of
    stitching several together.

    Call this before proposing new work on a project, so you don't re-propose
    something already done, already in an open approval, or already rejected.

    Args:
        params (GetProjectBriefingInput): project_id (required) and
            response_format ('markdown' or 'json').

    Returns:
        str: Markdown briefing, or JSON with schema:
        {
            "id": str, "name": str, "phase": str, "pct": int,
            "done": int, "total": int, "blocked": int, "updated_at": str,
            "charter_objective": str, "pm_note": str,
            "staff": [{"agent_id": str, "name": str, "role": str}],
            "tasks_todo": [...], "tasks_doing": [...], "tasks_done": [...],
            "risks": [...], "notes": [...], "open_approvals": [...],
            "recent_audit": [...] (most recent 15, newest first)
        }

    Examples:
        - "What's already been done on Sentinel, and what's still open?" ->
          project_id="sentinel"

    Error Handling:
        - Unknown project_id returns "Error: project 'x' not found..." with a
          hint to call atlas_get_portfolio_snapshot to see valid ids.
    """
    try:
        data = await _request("GET", f"/projects/{params.project_id}/briefing")
        if params.response_format == ResponseFormat.JSON:
            return json.dumps(data, indent=2)
        return _format_briefing_markdown(data)
    except Exception as e:
        return _handle_api_error(e, params.project_id)


@mcp.tool(
    name="atlas_log_audit_event",
    annotations={
        "title": "Log an Atlas OS Audit Event",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def atlas_log_audit_event(params: LogAuditEventInput) -> str:
    """Record something audit-worthy that isn't tied to a specific project field changing.

    Use atlas_update_project_status instead if what happened is really a
    change to a project's phase/pct/tasks/note — that tool logs its own audit
    entry automatically. Use this tool for everything else worth a record:
    a review with no changes, a decision made, a risk noticed.

    Args:
        params (LogAuditEventInput): text (required, one sentence), agent_id
            (optional — omit for a human/session self-report), tag (default
            "self-report"), tone (default "org").

    Returns:
        str: JSON of the created audit event:
        {
            "id": int, "text": str, "agent_label": str, "tag": str,
            "tone": str, "created_at": str (ISO timestamp)
        }

    Examples:
        - "Reviewed Sentinel's auth flow, no changes needed" -> text="Reviewed
          Sentinel's auth flow, no changes needed", tag="review"

    Error Handling:
        - If agent_id is set but doesn't match a real installed agent:
          "Error: Agent 'x' not found."
    """
    try:
        data = await _request("POST", "/audit", json=params.model_dump())
        return json.dumps(data, indent=2)
    except Exception as e:
        return _handle_api_error(e)


if __name__ == "__main__":
    mcp.run()
