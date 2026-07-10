from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/support-cases", tags=["support-cases"])

VALID_SEVERITIES = ("low", "medium", "high", "critical")
VALID_STATUSES = ("open", "investigating", "waiting", "resolved")


@router.get("", response_model=list[schemas.SupportCaseOut])
def list_cases(project_id: str = None, status: str = None, db: Session = Depends(get_db)):
    q = db.query(models.SupportCase)
    if project_id:
        q = q.filter(models.SupportCase.project_id == project_id)
    if status:
        q = q.filter(models.SupportCase.status == status)
    return q.order_by(models.SupportCase.created_at.desc()).all()


@router.get("/{case_id}", response_model=schemas.SupportCaseOut)
def get_case(case_id: int, db: Session = Depends(get_db)):
    case = db.get(models.SupportCase, case_id)
    if not case:
        raise HTTPException(404, "Support case not found")
    return case


@router.post("/{project_id}", response_model=schemas.SupportCaseOut)
def create_case(project_id: str, body: schemas.SupportCaseCreate, db: Session = Depends(get_db)):
    if not db.get(models.Project, project_id):
        raise HTTPException(404, f"Project '{project_id}' not found")
    if body.severity not in VALID_SEVERITIES:
        raise HTTPException(400, f"severity must be one of {VALID_SEVERITIES}")

    case = models.SupportCase(
        project_id=project_id, reporter=body.reporter, title=body.title,
        description=body.description, severity=body.severity,
    )
    db.add(case)
    db.flush()

    db.add(models.AuditEvent(
        agent_id=None, project_id=project_id, mono="",
        text=f"Support case raised by {body.reporter}: {body.title}",
        agent_label="owned by you", tag="support-case", tone="amber",
    ))

    db.commit()
    db.refresh(case)
    return case


@router.patch("/{case_id}", response_model=schemas.SupportCaseOut)
def update_case(case_id: int, body: schemas.SupportCaseUpdate, db: Session = Depends(get_db)):
    case = db.get(models.SupportCase, case_id)
    if not case:
        raise HTTPException(404, "Support case not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields provided to update")
    if "status" in changes and changes["status"] not in VALID_STATUSES:
        raise HTTPException(400, f"status must be one of {VALID_STATUSES}")
    if "severity" in changes and changes["severity"] not in VALID_SEVERITIES:
        raise HTTPException(400, f"severity must be one of {VALID_SEVERITIES}")

    status_changed = "status" in changes and changes["status"] != case.status
    new_status = changes.get("status")
    for field, value in changes.items():
        setattr(case, field, value)
    if status_changed and new_status == "resolved":
        case.resolved_at = datetime.utcnow()

    if status_changed:
        db.add(models.AuditEvent(
            agent_id=None, project_id=case.project_id, mono="",
            text=f"Support case #{case.id} ({case.reporter}) marked {new_status}: {case.title}",
            agent_label="owned by you", tag="support-case", tone="grn" if new_status == "resolved" else "org",
        ))

    db.commit()
    db.refresh(case)
    return case


@router.post("/{case_id}/create-bug", response_model=schemas.TaskOut)
def create_bug_from_case(case_id: int, db: Session = Depends(get_db)):
    """The bridge between a support case and real dev work — turns a
    confirmed defect into a real, trackable bug task without losing the
    link back to who reported it. The case itself stays open/investigating
    until the linked bug is actually fixed; this doesn't auto-resolve it."""
    case = db.get(models.SupportCase, case_id)
    if not case:
        raise HTTPException(404, "Support case not found")
    if case.linked_task_id:
        raise HTTPException(400, f"Case already linked to task {case.linked_task_id}")

    task = models.ProjectTask(
        title=f"[{case.reporter}] {case.title}", project_id=case.project_id,
        role="Dev", kind="bug", severity=case.severity, status="todo",
    )
    db.add(task)
    db.flush()

    case.linked_task_id = task.id
    db.add(models.AuditEvent(
        agent_id=None, project_id=case.project_id, task_id=task.id, mono="",
        text=f"Created bug from support case #{case.id} ({case.reporter}): {task.title}",
        agent_label="owned by you", tag="assigned", tone="org",
    ))

    db.commit()
    db.refresh(task)
    return task
