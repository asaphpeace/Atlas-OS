from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from . import tasks as tasks_router
from .chat import CONTEXT_TO_AGENT, _get_or_create_thread

router = APIRouter(prefix="/api/approvals", tags=["approvals"])
AGENT_TO_CONTEXT = {v: k for k, v in CONTEXT_TO_AGENT.items()}
# Evidence-based cap, not arbitrary: real propose_approval calls this session
# succeeded cleanly at 5 proposed_tasks, degraded (malformed justification
# field) at 7, and were abandoned entirely (fabricated success, zero tool
# call) at 9 — larger single-call structured payloads measurably increase
# the model's odds of botching or skipping the call. Forcing a split into
# multiple smaller approvals is more reliable than one large one.
MAX_PROPOSED_TASKS = 5


@router.get("", response_model=list[schemas.ApprovalOut])
def list_approvals(status: str = "pending", db: Session = Depends(get_db)):
    q = db.query(models.Approval)
    if status:
        q = q.filter(models.Approval.status == status)
    return q.order_by(models.Approval.created_at.desc()).all()


@router.get("/{approval_id}", response_model=schemas.ApprovalOut)
def get_approval(approval_id: str, db: Session = Depends(get_db)):
    """Regardless of status — this is how an audit-log drill-down looks up
    a resolved approval's justification and resolution_note, since the list
    endpoint only shows pending ones by default."""
    ap = db.get(models.Approval, approval_id)
    if not ap:
        raise HTTPException(404, "Approval not found")
    return ap


@router.post("", response_model=schemas.ApprovalOut)
def create_approval(body: schemas.ApprovalCreate, db: Session = Depends(get_db)):
    """The path an agent (or the MCP server, on an agent's behalf) uses to
    gate a risky action — justification is required in spirit even though
    not enforced at the schema level, since an approval with no reasoning
    defeats the point of asking for one."""
    agent = db.get(models.Agent, body.agent_id)
    if not agent:
        raise HTTPException(404, f"Agent '{body.agent_id}' not found")
    if body.project_id and not db.get(models.Project, body.project_id):
        raise HTTPException(404, f"Project '{body.project_id}' not found")
    if body.task_id and not db.get(models.ProjectTask, body.task_id):
        raise HTTPException(404, f"Task '{body.task_id}' not found")

    if body.proposed_tasks and len(body.proposed_tasks) > MAX_PROPOSED_TASKS:
        raise HTTPException(
            400,
            f"Too many proposed_tasks in one approval ({len(body.proposed_tasks)}, max {MAX_PROPOSED_TASKS}). "
            "Split this into multiple propose_approval calls instead — each becomes its own approval card. "
            "Large single batches are where this has actually gone wrong before.",
        )

    # Validated up front, not at approval time — a bad project/agent/parent
    # reference should fail loudly now, not silently drop a task days later
    # when the founder finally gets to reviewing this.
    for pt in body.proposed_tasks or []:
        if pt.project_id and not db.get(models.Project, pt.project_id):
            raise HTTPException(404, f"Proposed task '{pt.title}' references unknown project '{pt.project_id}'")
        if pt.agent_id and not db.get(models.Agent, pt.agent_id):
            raise HTTPException(404, f"Proposed task '{pt.title}' references unknown agent '{pt.agent_id}'")
        if pt.parent_task_id and not db.get(models.ProjectTask, pt.parent_task_id):
            raise HTTPException(404, f"Proposed task '{pt.title}' references unknown parent task '{pt.parent_task_id}'")

    ap = models.Approval(
        agent_id=body.agent_id, project_id=body.project_id, task_id=body.task_id, title=body.title, sub=body.sub,
        justification=body.justification, tag=body.tag, tone=body.tone, urgent=body.urgent,
        proposed_tasks=[pt.model_dump(mode="json") for pt in body.proposed_tasks] if body.proposed_tasks else None,
    )
    db.add(ap)
    db.flush()  # need ap.id before we can link the audit event to it

    db.add(models.AuditEvent(
        agent_id=ap.agent_id, approval_id=ap.id, project_id=ap.project_id, task_id=ap.task_id,
        mono=agent.mono,
        text=f"Proposed: {ap.title}",
        agent_label=f"{agent.name} · awaiting your decision",
        tag="proposed", tone=ap.tone,
    ))

    db.commit()
    db.refresh(ap)
    return ap


def _resolve(approval_id: str, verb: str, note: str | None, db: Session) -> models.Approval:
    ap = db.get(models.Approval, approval_id)
    if not ap or ap.status != "pending":
        raise HTTPException(404, "Pending approval not found")
    ap.status = verb
    ap.resolved_at = datetime.utcnow()
    ap.resolution_note = note

    prefix = "You approved: " if verb == "approved" else "You rejected: "
    suffix = f" — because {note}" if note else ""
    db.add(models.AuditEvent(
        agent_id=ap.agent_id, approval_id=ap.id, project_id=ap.project_id, task_id=ap.task_id,
        mono=(ap.agent.mono if ap.agent else ""),
        text=prefix + ap.title + suffix,
        agent_label=(ap.agent.name if ap.agent else "") + " · gated action",
        tag=verb,
        tone="grn" if verb == "approved" else "red",
    ))

    # The audit event above is only ever seen if someone goes looking at the
    # audit log — it never reaches the agent that actually proposed this, so
    # a rejection with real feedback would otherwise vanish into a log no one
    # queries. If the proposer is a real chat agent, feed the outcome back
    # into its own thread the same way any other turn arrives, so the next
    # time it's asked about this it already knows — and can be told to redo it.
    if verb == "rejected" and ap.agent_id in AGENT_TO_CONTEXT:
        context = AGENT_TO_CONTEXT[ap.agent_id]
        thread = _get_or_create_thread(context, db)
        reason = f' Reason given: "{note}"' if note else " No reason given."
        db.add(models.ChatMessage(
            thread_id=thread.id, role="user",
            text=f'[Approval outcome] Your proposal "{ap.title}" was rejected.{reason} Redo it accordingly.',
        ))

    # Approving used to be a dead end — status flipped, an audit line got
    # written, and whatever work the approval described stayed as prose
    # forever, invisible on the actual project. If the proposal carried
    # structured tasks, materialize each into a real ProjectTask now, so
    # approval actually produces the thing it approved rather than just a
    # verdict on it.
    created_ids: list[int] = []
    failures: list[str] = []
    if verb == "approved" and ap.proposed_tasks:
        for pt in ap.proposed_tasks:
            try:
                task = tasks_router.create_task_record(
                    schemas.TaskCreate(**pt), db, initiated_by=ap.agent_id,
                )
                created_ids.append(task.id)
            except HTTPException as e:
                failures.append(f"{pt.get('title', '?')}: {e.detail}")

        summary = f"Materialized {len(created_ids)} task(s) from approved proposal: {ap.title}"
        if failures:
            summary += f" ({len(failures)} failed — {'; '.join(failures)})"
        db.add(models.AuditEvent(
            agent_id=ap.agent_id, approval_id=ap.id, project_id=ap.project_id,
            mono=(ap.agent.mono if ap.agent else ""),
            text=summary,
            agent_label=(ap.agent.name if ap.agent else "") + " · gated action",
            tag="materialized", tone="grn" if not failures else "amber",
        ))

    db.commit()
    db.refresh(ap)
    return ap


@router.post("/{approval_id}/approve", response_model=schemas.ApprovalOut)
def approve(approval_id: str, body: schemas.ApprovalResolve = schemas.ApprovalResolve(), db: Session = Depends(get_db)):
    return _resolve(approval_id, "approved", body.resolution_note, db)


@router.post("/{approval_id}/reject", response_model=schemas.ApprovalOut)
def reject(approval_id: str, body: schemas.ApprovalResolve = schemas.ApprovalResolve(), db: Session = Depends(get_db)):
    return _resolve(approval_id, "rejected", body.resolution_note, db)
