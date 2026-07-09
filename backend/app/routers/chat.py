import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import logos, models, schemas
from ..database import get_db
from . import projects as projects_router

router = APIRouter(prefix="/api/chat", tags=["chat"])

# Substring match against the lowercased message — order matters where one
# alias is a prefix of another ("mechanic" before "mechanic os" would still
# match, so only the more specific keys need listing).
PROJECT_ALIASES = {
    "atlas os": "atlas-os",
    "sentinel": "sentinel",
    "command": "command",
    "mechanic os": "mechanic-os",
    "mechanic": "mechanic-os",
    "event os": "event-os",
}


def _match_project(q: str) -> str | None:
    for alias, project_id in PROJECT_ALIASES.items():
        if alias in q:
            return project_id
    return None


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
    if context not in ("cos", "pm"):
        raise HTTPException(400, "context must be 'cos' or 'pm'")
    thread = _get_or_create_thread(context, db)
    return thread.messages


def _status_reply(text: str, db: Session) -> str:
    """Pulls real data via build_briefing/the project table instead of a
    canned sentence — this is the one branch that used to be entirely
    hardcoded (fabricated mailsentry.co.za copy, static phase labels)."""
    q = text.lower()
    project_id = _match_project(q)
    if project_id:
        b = projects_router.build_briefing(project_id, db)
        if not b:
            return f"No project '{project_id}' on file."
        bits = [f"{b.name}: {b.phase} phase, {b.done}/{b.total} tasks done"]
        if b.blocked:
            bits.append(f"{b.blocked} blocked")
        if b.open_approvals:
            bits.append(f"{len(b.open_approvals)} approval(s) waiting on you")
        summary = ", ".join(bits) + "."
        if b.recent_audit:
            summary += f" Latest: {b.recent_audit[0].text}."
        if b.notes:
            summary += f" {len(b.notes)} reference doc(s) on file (Notes tab)."
        return summary

    projects = db.query(models.Project).order_by(models.Project.name).all()
    lines = [f"{p.name}: {p.phase} ({p.done}/{p.total} done)" for p in projects]
    return "Portfolio:\n" + "\n".join(lines) + "\nWant detail on one specifically?"


def reply_for(text: str, pm: bool, db: Session) -> str:
    """Placeholder reply logic — keyword-matched, NOT a real LLM call. Swap
    this out for an actual Claude/Agent SDK call once agents are wired to
    real tools. Status replies now pull real data (see _status_reply);
    everything else here is still canned, kept honest about current state:
    only Security is real right now, everything else is an unrealized
    Marketplace item.
    """
    q = text.lower()
    if re.search(r"status on|status of|status|sentinel|command|mechanic|event os|atlas os", q):
        return _status_reply(text, db)
    if re.search(r"attention|sign|need|today", q):
        return ("Nothing's actually gated right now — no fake approvals queued. Once a real agent takes "
                "a real risky action, it'll show up here for your sign-off instead of executing blind.")
    if re.search(r"overnight|happen|away|last night", q):
        return ("Nothing ran overnight yet — Security's the only agent doing real work, and the audit "
                "log only has entries for things you've actually approved or rejected in this app.")
    if re.search(r"risk|danger|blocked|worried|weak", q):
        return ("Biggest real gap: Billing/Dunning and Channel Partner Manager aren't installed yet, and "
                "those were the two highest-priority roles from the SaaS role audit — failed-payment churn "
                "and the MSP channel motion are where real money is. Open the Marketplace?")
    if re.search(r"hire|add|install|plugin|agent|staff", q):
        return ("You add capability by installing from the Marketplace — each becomes a real agent I "
                "orchestrate and Atlas staffs onto projects. I'd start with Billing Ops or Channel Partner "
                "Manager given where they rank on the SaaS gap list. Open the Plugin Marketplace?")
    if re.search(r"atlas|pm|project manager|program", q):
        return ("Atlas is your one Program Manager across the whole portfolio — it keeps a live summary "
                "of every project and runs a focused thread per project, so it staffs agents without "
                "double-booking. It's in the Project Office.")
    return "On it. I'll coordinate the relevant agents and report back — anything needing your sign-off lands in 'Needs you'."


@router.post("/{context}/messages", response_model=list[schemas.ChatMessageOut])
def post_message(context: str, body: schemas.ChatMessageCreate, db: Session = Depends(get_db)):
    if context not in ("cos", "pm"):
        raise HTTPException(400, "context must be 'cos' or 'pm'")
    thread = _get_or_create_thread(context, db)
    history = list(thread.messages)  # captured before the new user turn is added

    user_msg = models.ChatMessage(thread_id=thread.id, role="user", text=body.text)
    db.add(user_msg)

    if context == "cos":
        # Real LLM, grounded in real data, with tool-use — see app/logos.py.
        reply_text = logos.get_reply(body.text, history, db)
        reply_role = "logos"
    else:
        # Atlas ('pm') isn't wired to a real model yet — stays canned for now.
        reply_text = reply_for(body.text, True, db)
        reply_role = "atlas"

    reply_msg = models.ChatMessage(thread_id=thread.id, role=reply_role, text=reply_text)
    db.add(reply_msg)

    db.commit()
    return [user_msg, reply_msg]
