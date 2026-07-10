from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("", response_model=list[schemas.AgentOut])
def list_agents(db: Session = Depends(get_db)):
    return db.query(models.Agent).all()


@router.get("/{agent_id}", response_model=schemas.AgentDetailOut)
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    agent = db.get(models.Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    return agent


@router.post("/{agent_id}/toggle-pause", response_model=schemas.AgentOut)
def toggle_pause(agent_id: str, db: Session = Depends(get_db)):
    agent = db.get(models.Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    agent.paused = not agent.paused
    db.commit()
    db.refresh(agent)
    return agent


@router.post("/{agent_id}/toggle-auto-execute", response_model=schemas.AgentOut)
def toggle_auto_execute(agent_id: str, db: Session = Depends(get_db)):
    agent = db.get(models.Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    if agent.is_human:
        raise HTTPException(400, f"{agent.name} is a real person, not an AI agent — there's nothing to auto-execute.")
    if not agent.auto_execute and agent.autonomy != "high":
        raise HTTPException(400, "Auto-execute requires 'high' autonomy — raise the autonomy level first.")
    agent.auto_execute = not agent.auto_execute
    db.commit()
    db.refresh(agent)
    return agent


@router.post("/{agent_id}/toggle-autonomy", response_model=schemas.AgentOut)
def toggle_autonomy(agent_id: str, db: Session = Depends(get_db)):
    agent = db.get(models.Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    agent.autonomy = "supervised" if agent.autonomy == "high" else "high"
    # Dropping back to supervised also turns off auto-execute — "supervised"
    # should genuinely mean a human clicks Start each time, not "supervised
    # in name, still firing on its own in practice."
    if agent.autonomy == "supervised":
        agent.auto_execute = False
    db.commit()
    db.refresh(agent)
    return agent
