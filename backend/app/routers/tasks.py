from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

VALID_STATUSES = ("todo", "doing", "done")
VALID_KINDS = ("task", "bug")
VALID_SEVERITIES = ("low", "medium", "high", "critical")


@router.get("", response_model=list[schemas.TaskOut])
def list_tasks(agent_id: str = None, project_id: str = None, db: Session = Depends(get_db)):
    q = db.query(models.ProjectTask)
    if agent_id:
        q = q.filter(models.ProjectTask.agent_id == agent_id)
    if project_id:
        q = q.filter(models.ProjectTask.project_id == project_id)
    return q.order_by(models.ProjectTask.created_at.desc()).all()


def create_task_record(body: schemas.TaskCreate, db: Session, initiated_by: str | None = None) -> models.ProjectTask:
    """Shared by the HTTP route and any agent (Logos's create_task tool) that
    creates a task directly. `initiated_by` is the agent id that actually
    triggered this — distinct from body.agent_id, which is who the task is
    assigned to. Without this distinction, a task Logos creates on your
    behalf looked identical to one you typed into Supervise yourself, which
    is exactly the kind of audit-trail inaccuracy this app exists to avoid."""
    agent = None
    if body.agent_id:
        agent = db.get(models.Agent, body.agent_id)
        if not agent:
            raise HTTPException(404, f"Agent '{body.agent_id}' not found")
    if body.project_id and not db.get(models.Project, body.project_id):
        raise HTTPException(404, f"Project '{body.project_id}' not found")
    if body.status not in VALID_STATUSES:
        raise HTTPException(400, f"status must be one of {VALID_STATUSES}")
    if body.kind not in VALID_KINDS:
        raise HTTPException(400, f"kind must be one of {VALID_KINDS}")
    if body.severity and body.severity not in VALID_SEVERITIES:
        raise HTTPException(400, f"severity must be one of {VALID_SEVERITIES}")
    if body.parent_task_id and not db.get(models.ProjectTask, body.parent_task_id):
        raise HTTPException(404, f"Parent task '{body.parent_task_id}' not found")

    task = models.ProjectTask(
        title=body.title, agent_id=body.agent_id, project_id=body.project_id,
        role=body.role, status=body.status, kind=body.kind, severity=body.severity,
        parent_task_id=body.parent_task_id, due_date=body.due_date,
    )
    db.add(task)
    db.flush()  # need task.id before we can link the audit event to it

    initiator = db.get(models.Agent, initiated_by) if initiated_by else None
    where = f" on {body.project_id}" if body.project_id else ""
    if agent and initiator and agent.id != initiator.id:
        verb = f"{initiator.name} assigned: {body.title}{where} to {agent.name}"
        label = f"{agent.name} · assigned by {initiator.name}"
    elif agent:
        verb, label = f"You assigned: {body.title}{where}", f"{agent.name} · assigned by you"
    elif initiator:
        verb, label = f"{initiator.name} added: {body.title}{where}", f"{initiator.name} · on your behalf"
    else:
        verb, label = f"You added: {body.title}{where}", "owned by you"

    db.add(models.AuditEvent(
        agent_id=agent.id if agent else None, project_id=body.project_id, task_id=task.id,
        mono=agent.mono if agent else (initiator.mono if initiator else ""),
        text=verb, agent_label=label,
        tag="assigned", tone="org",
    ))

    db.commit()
    db.refresh(task)

    if agent and agent.auto_execute:
        _try_auto_execute(task.id, db)

    return task


@router.post("", response_model=schemas.TaskOut)
def assign_task(body: schemas.TaskCreate, db: Session = Depends(get_db)):
    return create_task_record(body, db)


def update_task_record(
    task_id: int, body: schemas.TaskUpdate, db: Session, initiated_by: str | None = None,
    usage: dict | None = None,
) -> models.ProjectTask:
    """Shared by the HTTP route (Kanban clicks, drag-and-drop, Supervise) and
    any agent completing work (Logos's complete_task tool). Status changes
    used to be completely silent — marking a task "done" left zero audit
    trail, agent or human. That's now logged the same way reassignment
    already was, so a "done" claim is always attributable and checkable."""
    task = db.get(models.ProjectTask, task_id)
    if not task:
        raise HTTPException(404, "Task not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields provided to update")
    if "status" in changes and changes["status"] not in VALID_STATUSES:
        raise HTTPException(400, f"status must be one of {VALID_STATUSES}")
    if "kind" in changes and changes["kind"] not in VALID_KINDS:
        raise HTTPException(400, f"kind must be one of {VALID_KINDS}")
    if "severity" in changes and changes["severity"] and changes["severity"] not in VALID_SEVERITIES:
        raise HTTPException(400, f"severity must be one of {VALID_SEVERITIES}")
    if "agent_id" in changes and changes["agent_id"] and not db.get(models.Agent, changes["agent_id"]):
        raise HTTPException(404, f"Agent '{changes['agent_id']}' not found")
    if "parent_task_id" in changes and changes["parent_task_id"] is not None:
        new_parent_id = changes["parent_task_id"]
        if new_parent_id == task_id:
            raise HTTPException(400, "A task cannot be its own parent")
        parent = db.get(models.ProjectTask, new_parent_id)
        if not parent:
            raise HTTPException(404, f"Parent task '{new_parent_id}' not found")
        ancestor = parent
        while ancestor is not None:
            if ancestor.id == task_id:
                raise HTTPException(400, "That would create a cycle in the task hierarchy")
            ancestor = ancestor.parent

    reassigned = "agent_id" in changes and changes["agent_id"] != task.agent_id
    status_changed = "status" in changes and changes["status"] != task.status
    new_status = changes.get("status")
    for field, value in changes.items():
        setattr(task, field, value)

    initiator = db.get(models.Agent, initiated_by) if initiated_by else None

    new_agent = None
    if reassigned:
        new_agent = db.get(models.Agent, task.agent_id) if task.agent_id else None
        if new_agent and initiator and new_agent.id != initiator.id:
            text = f"{initiator.name} reassigned: {task.title} to {new_agent.name}"
            label = f"{new_agent.name} · reassigned by {initiator.name}"
        elif new_agent:
            text, label = f"You reassigned: {task.title} to {new_agent.name}", f"{new_agent.name} · reassigned by you"
        elif initiator:
            text, label = f"{initiator.name} unassigned: {task.title}", f"unassigned by {initiator.name}"
        else:
            text, label = f"You unassigned: {task.title}", "unassigned by you"
        db.add(models.AuditEvent(
            agent_id=task.agent_id, project_id=task.project_id, task_id=task.id,
            mono=new_agent.mono if new_agent else "",
            text=text, agent_label=label,
            tag="assigned", tone="org",
        ))

    if status_changed:
        if initiator:
            text, label = f"{initiator.name} marked {new_status}: {task.title}", f"{initiator.name} · on your behalf"
        else:
            text, label = f"You marked {new_status}: {task.title}", "owned by you"
        db.add(models.AuditEvent(
            agent_id=initiator.id if initiator else None, project_id=task.project_id, task_id=task.id,
            mono=initiator.mono if initiator else "",
            text=text, agent_label=label,
            tag="status", tone="grn" if new_status == "done" else "org",
            usage=usage,
        ))

    db.commit()
    db.refresh(task)

    if reassigned and new_agent and new_agent.auto_execute:
        _try_auto_execute(task.id, db)

    return task


def _try_auto_execute(task_id: int, db: Session):
    """Fire-and-log: a failed auto-execution should never break the
    assignment call that triggered it. Deferred import to avoid a circular
    import (llm_agents imports this module for create_task/complete_task)."""
    from .. import llm_agents
    try:
        llm_agents.execute_task(task_id, db)
    except Exception as e:
        llm_agents.logger.warning("auto_execute failed for task %s: %s", task_id, e)


@router.patch("/{task_id}", response_model=schemas.TaskOut)
def update_task(task_id: int, body: schemas.TaskUpdate, db: Session = Depends(get_db)):
    return update_task_record(task_id, body, db)


@router.post("/{task_id}/execute", response_model=schemas.TaskOut)
def execute_task_route(task_id: int, db: Session = Depends(get_db)):
    """Manual trigger — the "Start task" button. Reuses the exact same
    engine as auto_execute; the only difference is who/what initiated it."""
    from .. import llm_agents
    llm_agents.execute_task(task_id, db)
    return db.get(models.ProjectTask, task_id)
