from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/projects", tags=["projects"])
VALID_PHASES = ("idea", "definition", "build", "launch", "operate")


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


def create_project_record(body: schemas.ProjectCreate, db: Session, initiated_by: str | None = None) -> models.Project:
    """Bare-bones on purpose: a real shell (id, name, phase, charter) with
    everything else (pct/done/total/blocked) starting genuinely at zero.
    Staff, tasks, and notes all have their own real creation paths already;
    duplicating them into a wizard here would just be two ways to do the
    same thing. initiated_by follows the same pattern as create_task_record
    — an agent (Think Tank's create_project tool) standing up a new project
    should be attributed honestly, not folded into "you onboarded"."""
    if db.get(models.Project, body.id):
        raise HTTPException(409, f"Project '{body.id}' already exists")
    if body.phase not in VALID_PHASES:
        raise HTTPException(400, f"phase must be one of {VALID_PHASES}")

    p = models.Project(id=body.id, name=body.name, phase=body.phase, charter_objective=body.charter_objective)
    db.add(p)
    db.flush()

    initiator = db.get(models.Agent, initiated_by) if initiated_by else None
    text = f"{initiator.name} created project: {p.name}" if initiator else f"You onboarded project: {p.name}"
    label = f"{initiator.name} · on your behalf" if initiator else "owned by you"
    db.add(models.AuditEvent(
        agent_id=initiator.id if initiator else None, project_id=p.id, mono=initiator.mono if initiator else "",
        text=text, agent_label=label, tag="onboarded", tone="org",
    ))

    db.commit()
    db.refresh(p)
    return p


@router.post("", response_model=schemas.ProjectOut)
def create_project(body: schemas.ProjectCreate, db: Session = Depends(get_db)):
    return _to_out(create_project_record(body, db))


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


def create_note_record(project_id: str, body: schemas.ProjectNoteCreate, db: Session, initiated_by: str | None = None) -> models.ProjectNote:
    """Shared by the HTTP route and any agent (Logos's complete_task tool)
    attaching real output to a task. initiated_by follows the same pattern
    as create_task_record — who actually triggered this, for honest audit
    attribution rather than defaulting everything to 'self-reported'."""
    if not db.get(models.Project, project_id):
        raise HTTPException(404, "Project not found")
    if body.task_id and not db.get(models.ProjectTask, body.task_id):
        raise HTTPException(404, f"Task '{body.task_id}' not found")

    note = models.ProjectNote(project_id=project_id, task_id=body.task_id, title=body.title, category=body.category, body=body.body)
    db.add(note)

    initiator = db.get(models.Agent, initiated_by) if initiated_by else None
    label = f"{initiator.name} · on your behalf" if initiator else f"{project_id} · self-reported"
    text = f"{initiator.name} added note: {body.title}" if initiator else f"Added note: {body.title}"
    db.add(models.AuditEvent(
        agent_id=None, project_id=project_id, task_id=body.task_id, mono=initiator.mono if initiator else "",
        text=text, agent_label=label, tag="self-report", tone="org",
    ))
    db.commit()
    db.refresh(note)
    return note


@router.post("/{project_id}/notes", response_model=schemas.ProjectNoteOut)
def create_note(project_id: str, body: schemas.ProjectNoteCreate, db: Session = Depends(get_db)):
    return create_note_record(project_id, body, db)


def update_note_record(note_id: int, body: schemas.ProjectNoteUpdate, db: Session, initiated_by: str | None = None) -> models.ProjectNote:
    """Revise a living document in place — a positioning doc, a plan — rather
    than always creating a disconnected duplicate. Distinct from creating a
    new note: this is for the same document evolving over time, attributed
    honestly to whoever actually made the revision."""
    note = db.get(models.ProjectNote, note_id)
    if not note:
        raise HTTPException(404, "Note not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields provided to update")
    for field, value in changes.items():
        setattr(note, field, value)

    initiator = db.get(models.Agent, initiated_by) if initiated_by else None
    label = f"{initiator.name} · on your behalf" if initiator else f"{note.project_id} · self-reported"
    text = f"{initiator.name} revised note: {note.title}" if initiator else f"Revised note: {note.title}"
    db.add(models.AuditEvent(
        agent_id=None, project_id=note.project_id, task_id=note.task_id,
        mono=initiator.mono if initiator else "",
        text=text, agent_label=label, tag="self-report", tone="org",
    ))
    db.commit()
    db.refresh(note)
    return note


@router.patch("/{project_id}/notes/{note_id}", response_model=schemas.ProjectNoteOut)
def update_note(project_id: str, note_id: int, body: schemas.ProjectNoteUpdate, db: Session = Depends(get_db)):
    note = db.get(models.ProjectNote, note_id)
    if not note or note.project_id != project_id:
        raise HTTPException(404, "Note not found")
    return update_note_record(note_id, body, db)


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
