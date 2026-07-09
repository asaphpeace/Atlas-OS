from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _to_out(p: models.Project) -> schemas.ProjectOut:
    return schemas.ProjectOut(
        id=p.id, name=p.name, phase=p.phase, pct=p.pct, done=p.done, total=p.total,
        blocked=p.blocked, tone=p.tone, pm_note=p.pm_note, charter_objective=p.charter_objective,
        updated_at=p.updated_at,
        staff_ids=[s.agent_id for s in p.staff],
        tasks=[schemas.ProjectTaskOut.model_validate(t) for t in p.tasks],
        risks=[schemas.ProjectRiskOut.model_validate(r) for r in p.risks],
    )


@router.get("", response_model=list[schemas.ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return [_to_out(p) for p in db.query(models.Project).all()]


@router.get("/{project_id}", response_model=schemas.ProjectOut)
def get_project(project_id: str, db: Session = Depends(get_db)):
    p = db.get(models.Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    return _to_out(p)


@router.patch("/{project_id}", response_model=schemas.ProjectOut)
def update_project(project_id: str, body: schemas.ProjectUpdate, db: Session = Depends(get_db)):
    p = db.get(models.Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields provided to update")

    for field, value in changes.items():
        setattr(p, field, value)
    p.updated_at = datetime.utcnow()

    summary = ", ".join(f"{k}={v}" for k, v in changes.items())
    db.add(models.AuditEvent(
        agent_id=None, project_id=p.id, mono="", text=f"Status update: {summary}",
        agent_label=f"{p.name} · self-reported", tag="self-report", tone="org",
    ))

    db.commit()
    db.refresh(p)
    return _to_out(p)


@router.get("/{project_id}/notes", response_model=list[schemas.ProjectNoteOut])
def list_notes(project_id: str, category: str = None, db: Session = Depends(get_db)):
    if not db.get(models.Project, project_id):
        raise HTTPException(404, "Project not found")
    q = db.query(models.ProjectNote).filter(models.ProjectNote.project_id == project_id)
    if category:
        q = q.filter(models.ProjectNote.category == category)
    return q.order_by(models.ProjectNote.created_at.desc()).all()


@router.post("/{project_id}/notes", response_model=schemas.ProjectNoteOut)
def create_note(project_id: str, body: schemas.ProjectNoteCreate, db: Session = Depends(get_db)):
    if not db.get(models.Project, project_id):
        raise HTTPException(404, "Project not found")

    note = models.ProjectNote(project_id=project_id, title=body.title, category=body.category, body=body.body)
    db.add(note)
    db.add(models.AuditEvent(
        agent_id=None, project_id=project_id, mono="", text=f"Added note: {body.title}",
        agent_label=f"{project_id} · self-reported", tag="self-report", tone="org",
    ))
    db.commit()
    db.refresh(note)
    return note


def build_briefing(project_id: str, db: Session) -> schemas.ProjectBriefing | None:
    """Everything an agent or Logos needs before acting or answering a status
    question on this project — one read instead of five, built entirely from
    fields that already exist and are already trusted. Shared by the HTTP
    endpoint below and Logos chat, so both draw from the same real data
    instead of chat having its own separate (and driftable) view of it."""
    p = db.get(models.Project, project_id)
    if not p:
        return None

    staff = [
        schemas.BriefingStaffOut(agent_id=s.agent.id, name=s.agent.name, role=s.agent.role)
        for s in p.staff
    ]

    def tasks_with_status(status: str):
        return [schemas.ProjectTaskOut.model_validate(t) for t in p.tasks if t.status == status]

    open_approvals = (
        db.query(models.Approval)
        .filter(models.Approval.project_id == project_id, models.Approval.status == "pending")
        .order_by(models.Approval.created_at.desc())
        .all()
    )
    recent_audit = (
        db.query(models.AuditEvent)
        .filter(models.AuditEvent.project_id == project_id)
        .order_by(models.AuditEvent.created_at.desc())
        .limit(15)
        .all()
    )

    return schemas.ProjectBriefing(
        id=p.id, name=p.name, phase=p.phase, pct=p.pct, done=p.done, total=p.total,
        blocked=p.blocked, updated_at=p.updated_at,
        charter_objective=p.charter_objective, pm_note=p.pm_note,
        staff=staff,
        tasks_todo=tasks_with_status("todo"),
        tasks_doing=tasks_with_status("doing"),
        tasks_done=tasks_with_status("done"),
        risks=[schemas.ProjectRiskOut.model_validate(r) for r in p.risks],
        notes=[schemas.ProjectNoteOut.model_validate(n) for n in p.notes],
        open_approvals=[schemas.ApprovalOut.model_validate(a) for a in open_approvals],
        recent_audit=[schemas.AuditEventOut.model_validate(a) for a in recent_audit],
    )


@router.get("/{project_id}/briefing", response_model=schemas.ProjectBriefing)
def get_briefing(project_id: str, db: Session = Depends(get_db)):
    briefing = build_briefing(project_id, db)
    if not briefing:
        raise HTTPException(404, "Project not found")
    return briefing
