from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import llm_agents, models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/chat", tags=["chat"])

CONTEXT_TO_AGENT = {"cos": "logos", "pm": "atlas"}


def _get_or_create_thread(context: str, db: Session) -> models.ChatThread:
    thread = db.query(models.ChatThread).filter(models.ChatThread.context == context).first()
    if not thread:
        thread = models.ChatThread(context=context)
        db.add(thread)
        db.commit()
        db.refresh(thread)
    return thread


@router.get("/{context}/messages", response_model=list[schemas.ChatMessageOut])
def get_messages(context: str, db: Session = Depends(get_db)):
    if context not in CONTEXT_TO_AGENT:
        raise HTTPException(400, "context must be 'cos' or 'pm'")
    thread = _get_or_create_thread(context, db)
    return thread.messages


@router.post("/{context}/messages", response_model=list[schemas.ChatMessageOut])
def post_message(context: str, body: schemas.ChatMessageCreate, db: Session = Depends(get_db)):
    if context not in CONTEXT_TO_AGENT:
        raise HTTPException(400, "context must be 'cos' or 'pm'")
    thread = _get_or_create_thread(context, db)
    history = list(thread.messages)  # captured before the new user turn is added

    user_msg = models.ChatMessage(thread_id=thread.id, role="user", text=body.text)
    db.add(user_msg)

    agent_id = CONTEXT_TO_AGENT[context]
    reply_text = llm_agents.get_reply(agent_id, body.text, history, db)
    reply_msg = models.ChatMessage(thread_id=thread.id, role=agent_id, text=reply_text)
    db.add(reply_msg)

    db.commit()
    return [user_msg, reply_msg]
