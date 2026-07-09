from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[schemas.AuditEventOut])
def list_audit(
    limit: int = 50,
    agent_id: Optional[str] = None,
    tag: Optional[str] = None,
    task_id: Optional[int] = None,
    since: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    """Filterable so "show me everything Security has ever done" — or "show
    me everything that ever happened to task #42" — is an actual query, not
    something you have to eyeball out of a flat list."""
    q = db.query(models.AuditEvent)
    if agent_id:
        q = q.filter(models.AuditEvent.agent_id == agent_id)
    if tag:
        q = q.filter(models.AuditEvent.tag == tag)
    if task_id:
        q = q.filter(models.AuditEvent.task_id == task_id)
    if since:
        q = q.filter(models.AuditEvent.created_at >= since)
    return q.order_by(models.AuditEvent.created_at.desc()).limit(limit).all()


@router.get("/{event_id}", response_model=schemas.AuditEventOut)
def get_audit_event(event_id: int, db: Session = Depends(get_db)):
    event = db.get(models.AuditEvent, event_id)
    if not event:
        raise HTTPException(404, "Audit event not found")
    return event


@router.post("", response_model=schemas.AuditEventOut)
def create_audit_event(body: schemas.AuditEventCreate, db: Session = Depends(get_db)):
    agent = None
    if body.agent_id:
        agent = db.get(models.Agent, body.agent_id)
        if not agent:
            raise HTTPException(404, f"Agent '{body.agent_id}' not found")

    event = models.AuditEvent(
        agent_id=body.agent_id,
        mono=agent.mono if agent else "",
        text=body.text,
        agent_label=agent.name if agent else "external report",
        tag=body.tag,
        tone=body.tone,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
