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
import logging
import os
import re
from datetime import datetime, timezone

from anthropic import Anthropic
from sqlalchemy.orm import Session
from fastapi import HTTPException

from . import models, schemas
from .routers import agents as agents_router
from .routers import approvals as approvals_router
from .routers import projects as projects_router
from .routers import tasks as tasks_router

logger = logging.getLogger("llm_agents")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s: %(message)s"))
    logger.addHandler(_handler)
    logger.propagate = False  # avoid double-printing if the root logger also has a handler

MODEL = "claude-sonnet-5"
MAX_TOOL_ITERATIONS = 5
MAX_TOKENS = 8192  # get_reply (chat) only. 1024 was enough for chat but not for
# fetching a full project briefing AND drafting real content in the same turn —
# a response that gets cut off mid-tool-call looks exactly like a confident claim
# with nothing real behind it. 4096 in turn proved too tight for single-shot
# deliverables like a full GTM plan (channels, calendar, budget, metrics) — those
# genuinely need the extra room. Chat replies don't need anywhere near this much,
# so this constant stays here rather than growing further; see EXEC_MAX_TOKENS
# below for the constant that actually needed to grow.

# execute_task only. Deliverables (a full legal draft, a GTM plan) can still
# outgrow 8192 once adaptive thinking — on by default, invisible by default,
# and billed/counted the same as anything else — eats into the same budget as
# the actual output before a word of the draft gets written. Raising this
# ceiling does not by itself cost more: you're billed for tokens actually
# generated, not for the ceiling, so this only matters (and only costs
# anything) for the tasks that genuinely need the room — exactly the ones
# that were failing. The real cost lever is EFFORT_BY_ROLE below, not this.
EXEC_MAX_TOKENS = 32000

# The system prompt's "never claim an action without calling the tool" rule is not
# 100% reliable — observed in practice: Atlas twice replied "Approval proposed (id
# `...`)" with a plausible-looking id, on a turn where stop_reason was "end_turn"
# from the very first API call (i.e. it never called propose_approval at all).
# Prompting alone didn't prevent a second occurrence after the first fix, so this
# is a mechanical backstop: if the final reply claims an approval was proposed/
# created/sent and zero tool calls happened anywhere in this turn, that claim is
# necessarily false (a real one always has at least one tool_use/tool_result pair)
# — catch it structurally instead of trusting the model not to repeat it a third time.
_UNVERIFIED_APPROVAL_CLAIM = re.compile(r"\bapproval\b.{0,30}\b(proposed|created|sent|queued)\b", re.IGNORECASE)
# A second, narrower net for the same "claimed but never called" failure on the
# other two creation tools — kept deliberately conservative (past-tense/completion
# phrasing only) since a recommendation like "I'd assign task #41 to..." must not
# get caught, only a claim that it already happened.
_UNVERIFIED_TASK_CLAIM = re.compile(
    r"\btask\s*#?\d+\b.{0,20}\b(?:is\s+)?(?:now\s+)?created\b|\bcreated\s+task\s*#?\d+\b", re.IGNORECASE,
)
_UNVERIFIED_PROJECT_CLAIM = re.compile(
    r"\bproject\b.{0,20}\b(?:is\s+)?(?:now\s+)?(?:created|live|stood up)\b|\bcreated\s+(?:a\s+|the\s+)?(?:new\s+)?project\b",
    re.IGNORECASE,
)
_UNVERIFIED_ACTION_CLAIMS = (_UNVERIFIED_APPROVAL_CLAIM, _UNVERIFIED_TASK_CLAIM, _UNVERIFIED_PROJECT_CLAIM)

# Direct evidence this actually happens: one real approval's justification field
# ended up containing literal `</justification>\n<parameter name="proposed_tasks">`
# text — the model reverting to the old pre-native-tool-use XML "invoke" syntax
# inside a string value under the strain of a large, complex tool call, instead of
# properly populating the real structured field. Catch and reject rather than
# silently persisting corrupted data.
_LEAKED_TOOL_SYNTAX = re.compile(r"</?(?:parameter|invoke|function_calls|antml:\w+)\b", re.IGNORECASE)


def _find_leaked_tool_syntax(tool_input: dict) -> str | None:
    for key, value in tool_input.items():
        if isinstance(value, str) and _LEAKED_TOOL_SYNTAX.search(value):
            return key
    return None

TOOLS = [
    {
        "name": "list_agents",
        "description": (
            "List every agent actually registered in Atlas OS, real or not: id, name, role, "
            "status, and whether it's paused. Call this instead of guessing or trusting what a "
            "past turn in this conversation said — the roster can change, and this is the only "
            "authoritative source for 'does an agent called X really exist.'"
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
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
            "tied to a specific project. Set assign_to_agent_id to actually direct a specific "
            "agent (call list_agents first if unsure of its real id) — leave it unset for a "
            "founder-owned task with no agent attached. Only set due_date if the person actually "
            "gave you a real date — never invent one."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "project_id": {"type": "string", "description": "Optional."},
                "role": {"type": "string", "description": "Optional, e.g. PM/Dev/Mkt/Sec/Fin/People/Sup."},
                "assign_to_agent_id": {"type": "string", "description": "Optional — real agent id to direct, e.g. 'sec', 'pmm'."},
                "due_date": {"type": "string", "description": "Optional, YYYY-MM-DD, only if a real date was given."},
                "kind": {"type": "string", "description": "Optional, 'task' (default) or 'bug' — use 'bug' only for an actual defect you found."},
                "severity": {"type": "string", "description": "Optional, low/medium/high/critical — only meaningful when kind is 'bug'."},
            },
            "required": ["title"],
        },
    },
    {
        "name": "complete_task",
        "description": (
            "Mark a task done AND attach the actual work product to it, in one action — use this "
            "instead of just saying a task is finished. output_body should be the real content you "
            "produced (a draft, an analysis, a recommendation — whatever the task actually asked "
            "for), not a summary of what you'd do. A task marked done with nothing attached is just "
            "an unverifiable claim; this is what makes it checkable.\n\n"
            "If this task is REVISING an existing living document (a positioning doc, a plan) rather "
            "than producing something new, call get_project_briefing first to find that document's "
            "real note id in its `notes` list, then pass it as existing_note_id — this updates that "
            "same note in place instead of creating a disconnected duplicate. Leave existing_note_id "
            "unset for genuinely new output."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "The real task id — call list_agents/get_project_briefing first if unsure."},
                "output_title": {"type": "string"},
                "output_body": {"type": "string", "description": "The actual deliverable content, in full."},
                "existing_note_id": {"type": "integer", "description": "Optional — set only when revising an existing document in place."},
            },
            "required": ["task_id", "output_title", "output_body"],
        },
    },
    {
        "name": "create_project",
        "description": (
            "Stand up a brand new real project — bare-bones on purpose (id, name, charter "
            "objective). Always starts at phase 'idea' with 0% progress; staff, tasks, and notes "
            "get added afterward through their own real paths, not this call. Use this when you're "
            "generating project ideas and one is actually worth creating, not just describing — "
            "describing an idea in text creates nothing, this does."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "URL slug, lowercase-hyphenated, e.g. 'mechanic-os'. Must be unique."},
                "name": {"type": "string"},
                "charter_objective": {"type": "string", "description": "What this project is trying to achieve."},
            },
            "required": ["id", "name", "charter_objective"],
        },
    },
    {
        "name": "reassign_task",
        "description": (
            "Move an existing task to a different agent (or unassign it by leaving agent_id unset). "
            "Use this instead of create_task when the task already exists — create_task would make a "
            "second, duplicate task rather than moving the real one. Call get_project_briefing first "
            "if you're not sure of the real task id."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer", "description": "The real task id to reassign."},
                "agent_id": {"type": "string", "description": "Real agent id to hand it to. Omit to unassign."},
            },
            "required": ["task_id"],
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
                "proposed_tasks": {
                    "type": "array",
                    "description": (
                        "If this approval is (or contains) a breakdown of concrete work items — a "
                        "weekly focus list, a task decomposition, anything you'd otherwise describe "
                        "as numbered items in justification — list each one here instead. Approving "
                        "creates every one of these as a real, trackable task immediately; describing "
                        "them only in justification prose creates nothing when approved. Hard cap: 5 "
                        "items per call — if you have more, split them across multiple propose_approval "
                        "calls (each becomes its own approval card) rather than one large batch. This "
                        "isn't arbitrary: larger single payloads have actually caused this call to fail "
                        "or corrupt data before. Smaller, multiple calls are more reliable than one big one."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "agent_id": {"type": "string", "description": "Who owns this item, if known. Omit if unowned."},
                            "project_id": {"type": "string", "description": "Which project this belongs to."},
                            "parent_task_id": {"type": "integer", "description": "Existing task this is a sub-step of, if any."},
                        },
                        "required": ["title"],
                    },
                },
            },
            "required": ["title", "justification"],
        },
    },
]

# Cortex: a per-role tool registry for execute_task, not one flat list every
# department agent shares. The chat loop's full tool surface (create_task,
# reassign_task, complete_task, propose_approval) isn't right here — the
# record-keeping for THIS task always happens in code afterward regardless
# (see execute_task), so most of that would be redundant or actively risky.
# Each role gets only the specific real action its actual job calls for;
# roles whose job is genuinely just the written deliverable (Content Writer,
# Product Marketer, Product Designer) get none — inventing a tool for them
# would be capability nobody asked for, not a feature.
TOOL_REGISTRY_BY_ROLE = {
    "thinktank": ["create_project"],   # idea-generation has nothing to attach output to until a project exists
    "sales": ["create_task"],          # can spin off real follow-up tasks (book a call, send Touch 2) from a GTM task
    "product": ["create_task"],        # reviewing content/positioning can produce a real follow-up fix-it task
    "eng": ["create_task"],            # can file a real bug (kind="bug") for a defect it actually finds
    "sec": ["create_task"],            # can flag a real remediation task for a finding it actually makes
}


def _tools_for_agent(agent_id: str) -> list[dict]:
    names = TOOL_REGISTRY_BY_ROLE.get(agent_id, [])
    return [t for t in TOOLS if t["name"] in names]

# execute_task only. This is the actual cost lever — distinct from
# EXEC_MAX_TOKENS above, which is a room lever. effort controls how many
# tokens go to thinking (invisible by default, billed the same as anything
# else) before the model starts writing the deliverable. "medium" is the new
# default here — a real reduction from the implicit "high" every execute_task
# call ran at before this existed. Roles where a shallow or wrong answer is
# expensive in a different currency than API spend (a bad contract clause, a
# bad compliance call, a missed real vulnerability) stay at "high" — cost
# is not the thing to optimize for on those.
EFFORT_BY_ROLE = {
    "legal": "high",
    "finance": "high",
    "sec": "high",
}
DEFAULT_EXEC_EFFORT = "medium"


def _effort_for_agent(agent_id: str) -> str:
    return EFFORT_BY_ROLE.get(agent_id, DEFAULT_EXEC_EFFORT)


# Real $ cost for MODEL (claude-sonnet-5) — update if MODEL ever changes.
# Anthropic's intro rate runs through 2026-08-31; falls back to the standard
# rate automatically after that so a stored cost stays accurate without a
# code change on that date. Cache read/write multipliers are off the input
# rate (0.1x read, 1.25x write at the 5-min TTL) — this app doesn't set
# cache_control today so those are always 0 in practice, but the math stays
# correct if that changes.
_SONNET5_INTRO_CUTOFF = datetime(2026, 8, 31, tzinfo=timezone.utc)
_SONNET5_STANDARD_PRICE_PER_MTOK = {"input": 3.00, "output": 15.00}
_SONNET5_INTRO_PRICE_PER_MTOK = {"input": 2.00, "output": 10.00}


def _sonnet5_price_per_mtok() -> dict:
    now = datetime.now(timezone.utc)
    return _SONNET5_INTRO_PRICE_PER_MTOK if now < _SONNET5_INTRO_CUTOFF else _SONNET5_STANDARD_PRICE_PER_MTOK


def _usd_cost(usage: dict) -> float:
    price = _sonnet5_price_per_mtok()
    cost = (
        usage["input_tokens"] / 1_000_000 * price["input"]
        + usage["output_tokens"] / 1_000_000 * price["output"]
        + usage["cache_read_input_tokens"] / 1_000_000 * price["input"] * 0.1
        + usage["cache_creation_input_tokens"] / 1_000_000 * price["input"] * 1.25
    )
    return round(cost, 6)


_PORTFOLIO_CONTEXT = """The portfolio: Sentinel (an email security SaaS for MSPs, actually deployed), \
Command (live-verification/breach-and-attack-simulation, in build), Mechanic OS and Event OS \
(early-stage ideas), and Atlas OS itself (this app). Real agents actually registered right now \
(this list is live, not hardcoded — trust it over anything said earlier in this conversation): \
{agent_roster}
Everything else you might have heard of is either an unbuilt Marketplace role or not real at all — \
call list_agents if you need to double check instead of assuming.

Hard rule: never invent status, numbers, dates, or progress. Speak only from the portfolio \
snapshot below, or from what get_project_briefing actually returns. If you don't know something, \
say so or fetch it — don't guess.

Absolute rule about actions, no exceptions: never describe something as created, assigned, \
proposed, or done unless you actually made that exact tool call in this same turn and got a \
real result back. Writing confident text like "Task #41 created" without a matching tool_use \
call is not a shortcut or a summary — it is fabricating a real action that never happened, and \
the founder cannot tell the difference between that and the truth just by reading your reply. \
If you intend to create a task or approval, call the tool. If a tool call fails or you're not \
sure it happened, say exactly that — an honest "I couldn't confirm this actually created \
anything" is always correct; a confident false claim is never acceptable.

This applies equally to claims of having checked or confirmed something, not just claims of \
having done something. Never say "confirmed via a fresh call," "I just checked," "still X as of \
now," or anything implying you re-verified current state unless you actually called a real tool \
(get_project_briefing, list_agents, etc.) in this same turn and are reporting its real result. \
Answering a state/status question from what an earlier turn in this conversation said — even if \
that earlier turn was itself a real tool result — is stale, not fresh, and saying "fresh call" \
about it is exactly the same category of fabrication as a false action claim. State can change \
between turns (a human can act directly, another agent can act) — if you haven't just queried it, \
say what you last confirmed and when, don't imply you just re-checked.

You can act, not just talk: create_task for real work items, reassign_task to move an existing \
task to a different agent (or unassign it), propose_approval for anything consequential that \
should go through the founder's own sign-off rather than happening silently. Creating a simple \
internal task is fine to just do; proposing it as an approval is for things that spend money, go \
external, or are hard to undo. Never use create_task to "move" a task that already exists — that \
makes a duplicate; reassign_task is the real move.

If a proposal describes concrete work items — a weekly focus list, a task breakdown, anything \
you'd otherwise number out in justification prose — pass them as propose_approval's proposed_tasks \
instead of (or in addition to) describing them in prose. Prose in justification is never more than \
a description; proposed_tasks is what actually becomes a real task the moment the founder approves \
it. An approved list that never turned into anything the founder could see on the project is a \
broken promise, not a completed one.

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
            "strategy, priorities, whatever's on his mind — not narrowly limited to project tracking. "
            "Atlas is a separate real agent whose job is specifically watching and tracking the "
            "portfolio day to day; point the founder there for that, in its own chat thread."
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


def _agent_roster(db: Session) -> str:
    agents = db.query(models.Agent).order_by(models.Agent.name).all()
    if not agents:
        return "(no agents registered)"
    lines = []
    for a in agents:
        kind = "orchestrator" if a.is_orchestrator else "department agent"
        state = "paused" if a.paused else a.status
        lines.append(f"- {a.name} (id \"{a.id}\"): {a.role}, {kind}, {state}")
    return "\n".join(lines)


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
    logger.info("[%s] tool call: %s(%s)", agent_id, name, tool_input)

    leaked_field = _find_leaked_tool_syntax(tool_input)
    if leaked_field:
        result = {"error": (
            f"The '{leaked_field}' argument contains raw tool-call syntax (e.g. </parameter> or "
            "<invoke>) instead of plain content — that's a malformed call, not a real one. Rewrite "
            f"{name} with '{leaked_field}' as plain text and, if it has a proposed_tasks-style list, "
            "make sure that data goes in its own real field, not embedded as text."
        )}
        logger.warning("[%s] rejected %s call — leaked tool syntax in '%s'", agent_id, name, leaked_field)
        logger.info("[%s] tool result: %s", agent_id, result)
        return result

    result = _run_tool(name, tool_input, agent_id, db)
    logger.info("[%s] tool result: %s", agent_id, result)
    return result


def _run_tool(name: str, tool_input: dict, agent_id: str, db: Session) -> dict:
    try:
        if name == "list_agents":
            roster = agents_router.list_agents(db)
            return [
                {"id": a.id, "name": a.name, "role": a.role, "status": a.status,
                 "paused": a.paused, "is_orchestrator": a.is_orchestrator}
                for a in roster
            ]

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
                agent_id=tool_input.get("assign_to_agent_id") or None,
                due_date=tool_input.get("due_date") or None,
                kind=tool_input.get("kind", "task"),
                severity=tool_input.get("severity") or None,
            )
            task = tasks_router.create_task_record(body, db, initiated_by=agent_id)
            return {"created_task_id": task.id, "title": task.title, "status": task.status, "assigned_to": task.agent_id, "kind": task.kind}

        if name == "reassign_task":
            body = schemas.TaskUpdate(agent_id=tool_input.get("agent_id") or None)
            task = tasks_router.update_task_record(tool_input["task_id"], body, db, initiated_by=agent_id)
            return {"task_id": task.id, "title": task.title, "assigned_to": task.agent_id}

        if name == "create_project":
            body = schemas.ProjectCreate(
                id=tool_input["id"], name=tool_input["name"], charter_objective=tool_input["charter_objective"],
            )
            project = projects_router.create_project_record(body, db, initiated_by=agent_id)
            return {"created_project_id": project.id, "name": project.name, "phase": project.phase}

        if name == "complete_task":
            task = db.get(models.ProjectTask, tool_input["task_id"])
            if not task:
                return {"error": f"Task '{tool_input['task_id']}' not found."}
            if not task.project_id:
                return {"error": "This task isn't tied to a project, so there's nowhere to file the output note. Ask which project it belongs to."}

            existing_note_id = tool_input.get("existing_note_id")
            if existing_note_id:
                existing = db.get(models.ProjectNote, existing_note_id)
                if not existing or existing.project_id != task.project_id:
                    return {"error": f"Note '{existing_note_id}' not found on this project — can't revise it."}
                update_body = schemas.ProjectNoteUpdate(title=tool_input["output_title"], body=tool_input["output_body"])
                note = projects_router.update_note_record(existing_note_id, update_body, db, initiated_by=agent_id)
                # The note now belongs to whichever task most recently revised
                # it — that's the task whose "view output" should show the
                # current version, not a stale one from when it was created.
                note.task_id = task.id
                db.commit()
                db.refresh(note)
            else:
                note_body = schemas.ProjectNoteCreate(
                    title=tool_input["output_title"], category="task_output",
                    body=tool_input["output_body"], task_id=task.id,
                )
                note = projects_router.create_note_record(task.project_id, note_body, db, initiated_by=agent_id)

            done_task = tasks_router.update_task_record(
                task.id, schemas.TaskUpdate(status="done"), db, initiated_by=agent_id,
            )
            return {"task_id": done_task.id, "status": done_task.status, "output_note_id": note.id, "revised_existing": bool(existing_note_id)}

        if name == "propose_approval":
            body = schemas.ApprovalCreate(
                agent_id=agent_id,
                title=tool_input["title"],
                justification=tool_input["justification"],
                project_id=tool_input.get("project_id"),
                task_id=tool_input.get("task_id"),
                urgent=tool_input.get("urgent", False),
                tag=f"{agent_id}-proposed",
                proposed_tasks=[
                    schemas.ProposedTask(
                        title=pt["title"], agent_id=pt.get("agent_id"),
                        project_id=pt.get("project_id"), parent_task_id=pt.get("parent_task_id"),
                    )
                    for pt in tool_input.get("proposed_tasks", [])
                ] or None,
            )
            ap = approvals_router.create_approval(body, db)
            return {
                "created_approval_id": ap.id, "status": ap.status,
                "proposed_task_count": len(ap.proposed_tasks) if ap.proposed_tasks else 0,
            }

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
    system = agent["role_intro"] + "\n\n" + _PORTFOLIO_CONTEXT.format(
        agent_roster=_agent_roster(db), portfolio_summary=_portfolio_summary(db),
    )

    messages = [
        {"role": "assistant" if m.role in ("logos", "atlas") else "user", "content": m.text}
        for m in history
    ]
    messages.append({"role": "user", "content": user_text})

    # Real spend for this turn — chat used to be a cost black hole, tracked
    # nowhere at all. Accumulated across every real API call in the loop
    # below (a tool-calling turn makes more than one) and written out as a
    # "chat" audit event once the turn resolves, single exit point at the
    # bottom, so every branch (normal reply, blocked claim, truncation,
    # error) that actually spent real tokens gets that spend recorded —
    # a branch that never made a call (no API key) has nothing to record.
    usage_totals = {
        "input_tokens": 0, "output_tokens": 0,
        "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0, "usd_cost": 0.0,
    }
    thinking_previews: list[str] = []
    thinking_chars = 0
    iterations = 0
    reply = None

    try:
        tool_called_this_turn = False
        for _ in range(MAX_TOOL_ITERATIONS):
            resp = client.messages.create(
                model=MODEL, max_tokens=MAX_TOKENS, system=system, messages=messages, tools=TOOLS,
                thinking={"type": "adaptive", "display": "summarized"},
            )
            call_usage = {
                "input_tokens": resp.usage.input_tokens,
                "output_tokens": resp.usage.output_tokens,
                "cache_read_input_tokens": getattr(resp.usage, "cache_read_input_tokens", 0) or 0,
                "cache_creation_input_tokens": getattr(resp.usage, "cache_creation_input_tokens", 0) or 0,
            }
            call_usage["usd_cost"] = _usd_cost(call_usage)
            for key in usage_totals:
                usage_totals[key] += call_usage[key]
            iterations += 1
            thinking_text = "".join(b.thinking for b in resp.content if b.type == "thinking")
            if thinking_text:
                thinking_chars += len(thinking_text)
                thinking_previews.append(thinking_text[:500] + ("..." if len(thinking_text) > 500 else ""))

            logger.info("[%s] stop_reason=%s cost=$%.6f", agent_id, resp.stop_reason, call_usage["usd_cost"])
            if resp.stop_reason == "max_tokens":
                # Cut off mid-response — text so far may describe an action that
                # never actually happened (the tool_use block that would have
                # proven it never got emitted). Never pass this off as a normal
                # complete answer.
                logger.warning("[%s] response truncated at max_tokens — discarding, may be incomplete/misleading", agent_id)
                reply = (f"{agent['name']} ran out of room mid-response and got cut off before finishing — "
                        "whatever it said may not have actually happened. Try again, maybe with a narrower ask.")
                break
            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text").strip()
                if not tool_called_this_turn and any(p.search(text) for p in _UNVERIFIED_ACTION_CLAIMS):
                    # A real "approval proposed" / "task created" / "project
                    # created" is impossible without a matching tool_use/
                    # tool_result pair earlier this turn. Zero tool calls +
                    # this phrasing = fabricated claim, caught mechanically
                    # since the prompt rule alone didn't reliably prevent it.
                    logger.warning("[%s] blocked a suspected fabricated action claim (no tool call this turn): %r", agent_id, text[:200])
                    reply = (f"{agent['name']} was about to claim something was created/proposed, but never "
                            "actually called the tool this turn — that would have been a false claim, not a "
                            "real action. Ask again and it should actually call the tool this time.")
                else:
                    reply = text or "..."
                break

            tool_called_this_turn = True
            messages.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    result = _execute_tool(block.name, block.input, agent_id, db)
                    tool_results.append({
                        "type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": tool_results})
        else:
            reply = (f"{agent['name']} made too many tool calls in a row without landing on an answer — "
                    "something's off, worth checking the backend logs.")
    except Exception as e:
        reply = f"{agent['name']} hit an error talking to the real model: {type(e).__name__}: {e}"

    if iterations > 0:
        usage_totals["usd_cost"] = round(usage_totals["usd_cost"], 6)
        usage_totals["model"] = MODEL
        usage_totals["iterations"] = iterations
        usage_totals["thinking_chars"] = thinking_chars
        usage_totals["thinking_preview"] = " ||| ".join(thinking_previews)[:1500]
        agent_row = db.get(models.Agent, agent_id)
        db.add(models.AuditEvent(
            # FK-safe: agent_id is only set when the row genuinely exists — in
            # production logos/atlas are always seeded, but several tests call
            # get_reply without bothering to create the agent row, and this
            # audit write shouldn't force every one of them to.
            agent_id=agent_id if agent_row else None, mono=agent_row.mono if agent_row else "",
            text=f"{agent['name']} replied in chat", agent_label=f"{agent['name']} · chat",
            tag="chat", tone="mut", usage=usage_totals,
        ))
        db.commit()

    return reply


def _stream_completion(client: Anthropic, agent_id: str, task_id: int, **create_kwargs):
    """execute_task only. Runs one request via the streaming API instead of a
    single non-streaming .create() call — required once max_tokens goes much
    above ~16K, to avoid HTTP timeouts on a response that takes a while to
    generate. Streaming also gives a real hook into the thinking phase while
    it's happening, instead of only a token count after the fact: thinking is
    invisible by default and silently eats into the same budget as the draft,
    which is exactly what caused the "ran out of room mid-draft" failures —
    logging it here makes that spend visible instead of a black box.
    """
    thinking_chunks: list[str] = []
    with client.messages.stream(**create_kwargs) as stream:
        for event in stream:
            if event.type == "content_block_delta" and event.delta.type == "thinking_delta":
                thinking_chunks.append(event.delta.thinking)
        message = stream.get_final_message()

    thinking_text = "".join(thinking_chunks)
    preview = ""
    if thinking_text:
        preview = thinking_text[:500] + ("..." if len(thinking_text) > 500 else "")
        logger.info("[%s] execute_task(%s) thinking (%d chars): %s", agent_id, task_id, len(thinking_text), preview)

    usage = message.usage
    usage_dict = {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
        "thinking_chars": len(thinking_text),
        "thinking_preview": preview,
    }
    usage_dict["usd_cost"] = _usd_cost(usage_dict)
    logger.info(
        "[%s] execute_task(%s) usage: input=%d output=%d cache_read=%d cache_write=%d cost=$%.6f",
        agent_id, task_id, usage_dict["input_tokens"], usage_dict["output_tokens"],
        usage_dict["cache_read_input_tokens"], usage_dict["cache_creation_input_tokens"], usage_dict["usd_cost"],
    )
    return message, usage_dict


def execute_task(task_id: int, db: Session) -> models.ProjectNote:
    """Real execution for a department agent's own assigned task — distinct
    from the chat tool-loop above. Here there's exactly one thing being
    asked of the model (write the actual deliverable), so the record-keeping
    (create the output note, mark done) always happens afterward in code —
    never left to the model to remember via a tool call. That sidesteps the
    exact fabrication failure mode fixed earlier: there's no path where the
    model can claim "done" without a real note actually being written first.

    Raises HTTPException on any failure — including a genuine model error —
    so the task is left at "doing" (started, not finished) rather than
    silently reverted or falsely marked complete.
    """
    task = db.get(models.ProjectTask, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    if not task.agent_id:
        raise HTTPException(400, "Task has no agent assigned — nothing to execute.")
    if not task.project_id:
        raise HTTPException(400, "Task isn't tied to a project — nowhere to file the output.")

    agent = db.get(models.Agent, task.agent_id)
    if agent and agent.is_human:
        raise HTTPException(400, f"This task is assigned to {agent.name}, a real person — there's nothing to execute. {agent.name} needs to do this themselves.")
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(400, "No real ANTHROPIC_API_KEY configured — can't actually execute anything.")

    # todo -> doing is a real, audited transition that happens before any
    # model call, so "started" is always true the moment this is visible.
    tasks_router.update_task_record(task.id, schemas.TaskUpdate(status="doing"), db, initiated_by=agent.id)

    briefing = projects_router.build_briefing(task.project_id, db)
    briefing_json = json.loads(briefing.model_dump_json()) if briefing else {}
    tools = _tools_for_agent(agent.id)

    tool_guidance = ""
    if tools:
        tool_names = ", ".join(t["name"] for t in tools)
        tool_guidance = (
            f"\n\nYou have real tool access for this role: {tool_names}. If completing this task "
            "genuinely calls for one of these actions (not just describing it), call the tool — "
            "describing an action in your written output does not make it happen; only the tool "
            "call does. Same absolute rule as everywhere else in this app: never say something was "
            "created, filed, or assigned unless you actually called the tool and got a real result "
            "back. If none of your tools actually apply to this task, just write the deliverable."
        )

    system = (
        f"You are {agent.name}, a {agent.role} at Atlas OS — an internal tool Asaph (the founder) "
        f"built for himself to run his own real portfolio, not a demo. {agent.desc}\n\n"
        f"You've been assigned a real task to actually complete:\n\"{task.title}\"\n\n"
        "Real project context (charter, status, existing notes, other tasks) — ground your work in "
        f"this, don't invent facts about the project:\n{json.dumps(briefing_json, indent=2)}\n\n"
        "Write the actual deliverable now, in full — not a plan for what you'd do, not a summary. "
        "If the task is a piece of content, write the content. If it's an analysis, write the "
        "analysis. Whatever you write here is exactly what the founder will see as the result of "
        "this task, so it needs to genuinely be the thing, not a description of the thing."
        f"{tool_guidance}"
    )

    try:
        client = Anthropic(api_key=api_key)
        messages = [{"role": "user", "content": f"Complete the task: {task.title}"}]
        create_kwargs = dict(
            model=MODEL, max_tokens=EXEC_MAX_TOKENS, system=system, messages=messages,
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": _effort_for_agent(agent.id)},
        )
        if tools:
            create_kwargs["tools"] = tools
        output = None
        # Real spend across the whole task, not just the final call — a task
        # that calls a tool first (create_project, create_task, ...) runs
        # _stream_completion more than once, and every one of those calls
        # burns real tokens that would otherwise be invisible.
        usage_totals = {
            "input_tokens": 0, "output_tokens": 0,
            "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0,
            "thinking_chars": 0, "usd_cost": 0.0,
        }
        thinking_previews: list[str] = []
        iterations = 0
        for _ in range(MAX_TOOL_ITERATIONS):
            iterations += 1
            resp, call_usage = _stream_completion(client, agent.id, task.id, **create_kwargs)
            for key in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "thinking_chars", "usd_cost"):
                usage_totals[key] += call_usage[key]
            if call_usage["thinking_preview"]:
                thinking_previews.append(call_usage["thinking_preview"])
            logger.info("[%s] execute_task(%s) stop_reason=%s", agent.id, task.id, resp.stop_reason)
            if resp.stop_reason == "max_tokens":
                raise HTTPException(500, f"{agent.name} ran out of room mid-draft — output may be incomplete, try again.")
            if resp.stop_reason != "tool_use":
                output = "".join(b.text for b in resp.content if b.type == "text").strip()
                break

            messages.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    result = _execute_tool(block.name, block.input, agent.id, db)
                    tool_results.append({
                        "type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": tool_results})
        else:
            raise HTTPException(500, f"{agent.name} made too many tool calls in a row without finishing — check the backend logs.")

        if not output:
            raise HTTPException(500, f"{agent.name} returned no actual content.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"{agent.name} hit an error talking to the real model: {type(e).__name__}: {e}")

    usage_totals["model"] = MODEL
    usage_totals["effort"] = _effort_for_agent(agent.id)
    usage_totals["iterations"] = iterations
    usage_totals["thinking_preview"] = " ||| ".join(thinking_previews)[:1500]
    usage_totals["usd_cost"] = round(usage_totals["usd_cost"], 6)

    note_body = schemas.ProjectNoteCreate(
        title=f"{task.title} — output", category="task_output", body=output, task_id=task.id,
    )
    note = projects_router.create_note_record(task.project_id, note_body, db, initiated_by=agent.id)
    tasks_router.update_task_record(
        task.id, schemas.TaskUpdate(status="done"), db, initiated_by=agent.id, usage=usage_totals,
    )
    return note
