from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("", response_model=list[schemas.MarketPluginOut])
def list_market(db: Session = Depends(get_db)):
    return db.query(models.MarketPlugin).all()


@router.post("/{plugin_id}/install", response_model=schemas.AgentOut)
def install(plugin_id: str, db: Session = Depends(get_db)):
    plugin = db.get(models.MarketPlugin, plugin_id)
    if not plugin or plugin.installed:
        raise HTTPException(404, "Plugin not found or already installed")

    plugin.installed = True

    agent = models.Agent(
        id=plugin.id, mono=plugin.mono, name=plugin.name, role=plugin.category,
        desc=plugin.desc, plugin=f"{plugin.name} plugin", tasks_today=0, week_actions=0,
        success_rate="—", autonomy="high", load_pct=12, status="onboarding", tone=plugin.tone,
        current_task="Onboarding — Atlas is wiring me into projects",
    )
    db.add(agent)
    db.flush()
    db.add(models.AgentActivity(agent_id=agent.id, text="Installed from marketplace"))

    cos_thread = db.query(models.ChatThread).filter(models.ChatThread.context == "cos").first()
    if cos_thread:
        db.add(models.ChatMessage(
            thread_id=cos_thread.id, role="logos",
            text=f"Installed {plugin.name}. Atlas is staffing it onto the projects that need it "
                 "— I'll route work automatically.",
        ))

    db.commit()
    db.refresh(agent)
    return agent
