from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api", tags=["feedback"])


@router.post("/feedback", response_model=schemas.AgentFeedbackOut)
def submit_feedback(body: schemas.AgentFeedbackCreate, db: Session = Depends(get_db)):
    if body.rating not in ("up", "down"):
        raise HTTPException(400, "rating must be 'up' or 'down'")
    if not db.get(models.Agent, body.agent_id):
        raise HTTPException(404, "Agent not found")

    fb = models.AgentFeedback(
        agent_id=body.agent_id, rating=body.rating, comment=body.comment,
        context_type=body.context_type, context_id=body.context_id,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb


@router.get("/agents/{agent_id}/feedback", response_model=list[schemas.AgentFeedbackOut])
def list_feedback(agent_id: str, db: Session = Depends(get_db)):
    if not db.get(models.Agent, agent_id):
        raise HTTPException(404, "Agent not found")
    return (
        db.query(models.AgentFeedback)
        .filter(models.AgentFeedback.agent_id == agent_id)
        .order_by(models.AgentFeedback.created_at.desc())
        .all()
    )
