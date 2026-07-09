import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def uid():
    return str(uuid.uuid4())


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True)  # short slug, e.g. 'sup', 'sec'
    mono = Column(String(4), nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    desc = Column(Text, default="")
    plugin = Column(String, default="")
    tasks_today = Column(Integer, default=0)
    week_actions = Column(Integer, default=0)
    success_rate = Column(String, default="—")
    autonomy = Column(String, default="supervised")  # 'supervised' | 'high'
    load_pct = Column(Integer, default=0)
    status = Column(String, default="idle")  # active|needs you|idle|onboarding
    tone = Column(String, default="mut")
    current_task = Column(Text, default="")
    paused = Column(Boolean, default=False)
    # Logos (chief of staff) and Atlas (program manager) sit at the portfolio
    # level, not the department roster — they're real Agent rows (so feedback
    # has something to attach to) but excluded from the Org & Agents grid.
    is_orchestrator = Column(Boolean, default=False)

    activity = relationship("AgentActivity", back_populates="agent", cascade="all, delete-orphan")
    feedback = relationship("AgentFeedback", back_populates="agent", cascade="all, delete-orphan")


class AgentActivity(Base):
    __tablename__ = "agent_activity"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent", back_populates="activity")


class Project(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    phase = Column(String, default="idea")  # idea|definition|build|launch|operate
    pct = Column(Integer, default=0)
    done = Column(Integer, default=0)
    total = Column(Integer, default=0)
    blocked = Column(Integer, default=0)
    tone = Column(String, default="work")
    pm_note = Column(Text, default="")
    charter_objective = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    staff = relationship("ProjectStaff", back_populates="project", cascade="all, delete-orphan")
    tasks = relationship("ProjectTask", back_populates="project", cascade="all, delete-orphan")
    risks = relationship("ProjectRisk", back_populates="project", cascade="all, delete-orphan")
    notes = relationship("ProjectNote", back_populates="project", cascade="all, delete-orphan")


class ProjectNote(Base):
    """Long-form reference material a project needs beyond a one-paragraph
    status note — a marketing plan, a product spec, anything an agent (once
    that role is actually installed) needs to read before it can act.
    category is freeform ('marketing_plan', 'product_spec', ...) rather than
    an enum, since the set of note types isn't fixed."""

    __tablename__ = "project_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    category = Column(String, default="general")
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="notes")


class ProjectStaff(Base):
    __tablename__ = "project_staff"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)

    project = relationship("Project", back_populates="staff")
    agent = relationship("Agent")


class ProjectTask(Base):
    """A unit of work. project_id is nullable — a task assigned directly to
    an agent (via the Supervise screen) doesn't have to belong to a project,
    the same way a manager can hand a subordinate a one-off task that isn't
    tied to a formal initiative."""

    __tablename__ = "project_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    title = Column(String, nullable=False)
    role = Column(String, default="")  # PM|Dev|Mkt|Sec|Fin|People|Sup
    agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    status = Column(String, default="todo")  # todo|doing|done
    blocked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Nullable, human-set only — never inferred or auto-computed. This is
    # what lets the Voyage view show a real date instead of just "ahead"
    # for a task, without violating the no-invented-dates rule.
    due_date = Column(Date, nullable=True)
    # Nullable self-reference so tasks can nest into a real Work Breakdown
    # Structure (epic/work-package -> subtask). null = top-level, same as
    # every task before this column existed. Progress still rolls up by hand
    # (parent.status isn't auto-derived from children) — revisit only if
    # manual upkeep actually becomes a problem in practice.
    parent_task_id = Column(Integer, ForeignKey("project_tasks.id"), nullable=True)

    project = relationship("Project", back_populates="tasks")
    agent = relationship("Agent")
    parent = relationship("ProjectTask", remote_side=[id], backref="subtasks")


class ProjectRisk(Base):
    __tablename__ = "project_risks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    severity = Column(String, default="medium")  # high|medium

    project = relationship("Project", back_populates="risks")


class Approval(Base):
    """A gated action. justification is the agent's stated reasoning for why
    this should happen — shown on the card so a decision can be made on an
    actual argument, not just a one-line title. resolution_note is the
    human's own reasoning for approving/rejecting, captured at decision time
    so the audit trail remembers *why* you decided, not just that you did."""

    __tablename__ = "approvals"

    id = Column(String, primary_key=True, default=uid)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    task_id = Column(Integer, ForeignKey("project_tasks.id"), nullable=True)
    tag = Column(String, default="")
    title = Column(String, nullable=False)
    sub = Column(String, default="")
    justification = Column(Text, default="")
    tone = Column(String, default="amber")
    urgent = Column(Boolean, default=False)
    status = Column(String, default="pending")  # pending|approved|rejected
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    resolution_note = Column(Text, nullable=True)

    agent = relationship("Agent")


class AuditEvent(Base):
    """approval_id/task_id let an entry be traced back to what generated it
    — the point isn't just recording *that* something happened, it's being
    able to reconstruct the full chain behind any one decision on demand."""

    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    approval_id = Column(String, ForeignKey("approvals.id"), nullable=True)
    task_id = Column(Integer, ForeignKey("project_tasks.id"), nullable=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    mono = Column(String(4), default="")
    text = Column(Text, nullable=False)
    agent_label = Column(String, default="")
    tag = Column(String, default="auto")
    tone = Column(String, default="grn")
    created_at = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent")


class MarketPlugin(Base):
    __tablename__ = "market_plugins"

    id = Column(String, primary_key=True)
    mono = Column(String(4), default="")
    name = Column(String, nullable=False)
    category = Column(String, default="")
    desc = Column(Text, default="")
    meta = Column(String, default="")
    installed = Column(Boolean, default=False)
    tone = Column(String, default="mut")


class ChatThread(Base):
    __tablename__ = "chat_threads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    context = Column(String, default="cos")  # 'cos' | 'pm'
    created_at = Column(DateTime, default=datetime.utcnow)

    messages = relationship("ChatMessage", back_populates="thread", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    thread_id = Column(Integer, ForeignKey("chat_threads.id"), nullable=False)
    role = Column(String, default="logos")  # logos|atlas|user
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    thread = relationship("ChatThread", back_populates="messages")


class AgentFeedback(Base):
    """Human feedback on an agent's work — the improvement loop.

    context_type/context_id point at whatever prompted the feedback
    (a chat message, a task, an approval, or just 'general'); nullable
    since general agent feedback isn't tied to one specific action.
    """

    __tablename__ = "agent_feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    rating = Column(String, nullable=False)  # 'up' | 'down'
    comment = Column(Text, default="")
    context_type = Column(String, default="general")  # general|chat_message|task|approval
    context_id = Column(String, nullable=True)
    acknowledged = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent", back_populates="feedback")
