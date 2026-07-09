from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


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

    ap = models.Approval(
        agent_id=body.agent_id, project_id=body.project_id, task_id=body.task_id, title=body.title, sub=body.sub,
        justification=body.justification, tag=body.tag, tone=body.tone, urgent=body.urgent,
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
    db.commit()
    db.refresh(ap)
    return ap


@router.post("/{approval_id}/approve", response_model=schemas.ApprovalOut)
def approve(approval_id: str, body: schemas.ApprovalResolve = schemas.ApprovalResolve(), db: Session = Depends(get_db)):
    return _resolve(approval_id, "approved", body.resolution_note, db)


@router.post("/{approval_id}/reject", response_model=schemas.ApprovalOut)
def reject(approval_id: str, body: schemas.ApprovalResolve = schemas.ApprovalResolve(), db: Session = Depends(get_db)):
    return _resolve(approval_id, "rejected", body.resolution_note, db)
