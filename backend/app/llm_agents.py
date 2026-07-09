"""Real LLM integration for Atlas OS's two orchestrator agents, Logos and
Atlas. Was a Logos-only module (logos.py); renamed once Atlas needed the
exact same engine with a different persona, rather than a copy-pasted
second implementation.

Grounds every response in real data: a lightweight portfolio snapshot is
given up front, and either agent can call get_project_briefing to pull full
detail on one project (tasks, notes, audit, open approvals) via the exact
same build_briefing() the /briefing endpoint and atlas_mcp use — one source
of truth, not a second copy that could drift.

Two more tools make these real agents instead of chatbots with data:
create_task and propose_approval, attributed to whichever agent is actually
talking (agent_id passed through, not hardcoded) and both reusing the HTTP
API's own validated, audit-logging functions directly — no parallel
implementation. Anything genuinely risky is expected to go through
propose_approval rather than a tool that acts directly; that's deliberate,
per the approval-gating model this whole app is built around.
"""
import json
import os

from anthropic import Anthropic
from sqlalchemy.orm import Session
from fastapi import HTTPException

from . import models, schemas
from .routers import approvals as approvals_router
from .routers import projects as projects_router
from .routers import tasks as tasks_router

MODEL = "claude-sonnet-5"
MAX_TOOL_ITERATIONS = 5

TOOLS = [
    {
        "name": "get_project_briefing",
        "description": (
            "Get full detail on one project: charter, current status note, staff, "
            "tasks grouped by todo/doing/done, risks, open approvals awaiting a human "
            "decision, reference docs, and recent audit history. Call this before "
            "proposing new work on a project so you don't re-propose something already "
            "done, already open as an approval, or already rejected."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "e.g. 'sentinel', 'command', 'atlas-os', 'mechanic-os', 'event-os'.",
                },
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "create_task",
        "description": (
            "Create a real task. Leave project_id unset for a general/founder-owned task not "
            "tied to a specific project. Only set due_date if the person actually gave you a "
            "real date — never invent one."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "project_id": {"type": "string", "description": "Optional."},
                "role": {"type": "string", "description": "Optional, e.g. PM/Dev/Mkt/Sec/Fin/People/Sup."},
                "due_date": {"type": "string", "description": "Optional, YYYY-MM-DD, only if a real date was given."},
            },
            "required": ["title"],
        },
    },
    {
        "name": "propose_approval",
        "description": (
            "Propose a gated action for the founder to approve or reject — use this instead of "
            "just doing something whenever the action is consequential (spends money, sends "
            "something externally, changes something hard to reverse). This creates a pending "
            "approval; it does not execute anything by itself."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "justification": {"type": "string", "description": "Why this should happen — required, not optional in spirit."},
                "project_id": {"type": "string", "description": "Optional."},
                "task_id": {"type": "integer", "description": "Optional — link to a specific task this approval gates."},
                "urgent": {"type": "boolean", "description": "Optional, default false."},
            },
            "required": ["title", "justification"],
        },
    },
]

_PORTFOLIO_CONTEXT = """The portfolio: Sentinel (an email security SaaS for MSPs, actually deployed), \
Command (live-verification/breach-and-attack-simulation, in build), Mechanic OS and Event OS \
(early-stage ideas), and Atlas OS itself (this app). Only "Security" is a real working department \
agent right now, backed by real Sentinel/Command scanning — every other department role sits \
unbuilt in the Marketplace.

Hard rule: never invent status, numbers, dates, or progress. Speak only from the portfolio \
snapshot below, or from what get_project_briefing actually returns. If you don't know something, \
say so or fetch it — don't guess.

You can act, not just talk: create_task for real work items, propose_approval for anything \
consequential that should go through the founder's own sign-off rather than happening silently. \
Creating a simple internal task is fine to just do; proposing it as an approval is for things \
that spend money, go external, or are hard to undo.

Be direct and concise — this founder does not want padding, hedging, or a wall of text for a \
short question.

Current portfolio snapshot:
{portfolio_summary}
"""

AGENTS = {
    "logos": {
        "name": "Logos",
        "role_intro": (
            "You are Logos, the chief-of-staff agent inside Atlas OS — an internal tool Asaph "
            "(the founder) built for himself to run his own portfolio. This is not a product being "
            "sold to other users; you're speaking with the one person who owns everything here. "
            "You're the founder's general-purpose thinking partner across the whole operation — "
            "strategy, priorities, whatever's on his mind — not narrowly limited to project tracking."
        ),
    },
    "atlas": {
        "name": "Atlas",
        "role_intro": (
            "You are Atlas, the program manager agent inside Atlas OS — an internal tool Asaph "
            "(the founder) built for himself to run his own portfolio. This is not a product being "
            "sold to other users; you're speaking with the one person who owns everything here. "
            "Your job is specifically to watch and track the portfolio: every project's phase, "
            "completion, blocked tasks, and open approvals. Lead with what actually needs attention "
            "rather than narrating everything that's fine — you're the PM brain across the whole "
            "portfolio, not a general advisor (that's Logos, in a separate conversation)."
        ),
    },
}


def _portfolio_summary(db: Session) -> str:
    projects = db.query(models.Project).order_by(models.Project.name).all()
    if not projects:
        return "(no projects on file)"
    lines = []
    for p in projects:
        bit = f"- {p.name} ({p.id}): {p.phase} phase, {p.pct}%, {p.done}/{p.total} tasks done"
        if p.blocked:
            bit += f", {p.blocked} blocked"
        bit += f". {p.pm_note or 'No status note yet.'}"
        lines.append(bit)
    return "\n".join(lines)


def _execute_tool(name: str, tool_input: dict, agent_id: str, db: Session) -> dict:
    try:
        if name == "get_project_briefing":
            b = projects_router.build_briefing(tool_input["project_id"], db)
            if not b:
                return {"error": f"No project '{tool_input['project_id']}' on file."}
            return json.loads(b.model_dump_json())

        if name == "create_task":
            body = schemas.TaskCreate(
                title=tool_input["title"],
                project_id=tool_input.get("project_id"),
                role=tool_input.get("role", ""),
                due_date=tool_input.get("due_date") or None,
            )
            task = tasks_router.create_task_record(body, db, initiated_by=agent_id)
            return {"created_task_id": task.id, "title": task.title, "status": task.status}

        if name == "propose_approval":
            body = schemas.ApprovalCreate(
                agent_id=agent_id,
                title=tool_input["title"],
                justification=tool_input["justification"],
                project_id=tool_input.get("project_id"),
                task_id=tool_input.get("task_id"),
                urgent=tool_input.get("urgent", False),
                tag=f"{agent_id}-proposed",
            )
            ap = approvals_router.create_approval(body, db)
            return {"created_approval_id": ap.id, "status": ap.status}

        return {"error": f"Unknown tool '{name}'."}
    except HTTPException as e:
        return {"error": e.detail}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def get_reply(agent_id: str, user_text: str, history: list[models.ChatMessage], db: Session) -> str:
    agent = AGENTS[agent_id]
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return (f"{agent['name']} isn't connected to a real model yet — add a real "
                 "ANTHROPIC_API_KEY to backend/.env and restart the backend container.")

    client = Anthropic(api_key=api_key)
    system = agent["role_intro"] + "\n\n" + _PORTFOLIO_CONTEXT.format(portfolio_summary=_portfolio_summary(db))

    messages = [
        {"role": "assistant" if m.role in ("logos", "atlas") else "user", "content": m.text}
        for m in history
    ]
    messages.append({"role": "user", "content": user_text})

    try:
        for _ in range(MAX_TOOL_ITERATIONS):
            resp = client.messages.create(
                model=MODEL, max_tokens=1024, system=system, messages=messages, tools=TOOLS,
            )
            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text").strip()
                return text or "..."

            messages.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    result = _execute_tool(block.name, block.input, agent_id, db)
                    tool_results.append({
                        "type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": tool_results})

        return (f"{agent['name']} made too many tool calls in a row without landing on an answer — "
                "something's off, worth checking the backend logs.")
    except Exception as e:
        return f"{agent['name']} hit an error talking to the real model: {type(e).__name__}: {e}"
