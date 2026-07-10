from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class AgentActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    text: str
    created_at: datetime


class AgentFeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    agent_id: str
    rating: str
    comment: str
    context_type: str
    context_id: Optional[str] = None
    acknowledged: bool
    created_at: datetime


class AgentFeedbackCreate(BaseModel):
    agent_id: str
    rating: str  # 'up' | 'down'
    comment: str = ""
    context_type: str = "general"
    context_id: Optional[str] = None


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    mono: str
    name: str
    role: str
    desc: str
    plugin: str
    tasks_today: int
    week_actions: int
    success_rate: str
    autonomy: str
    load_pct: int
    status: str
    tone: str
    current_task: str
    paused: bool
    is_orchestrator: bool
    auto_execute: bool
    is_human: bool = False


class AgentDetailOut(AgentOut):
    activity: List[AgentActivityOut] = []
    feedback: List[AgentFeedbackOut] = []


class ProjectTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    role: str
    agent_id: Optional[str] = None
    status: str
    blocked: bool
    kind: str = "task"
    severity: Optional[str] = None
    parent_task_id: Optional[int] = None
    due_date: Optional[date] = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: Optional[str] = None
    title: str
    role: str
    agent_id: Optional[str] = None
    status: str
    blocked: bool
    kind: str = "task"
    severity: Optional[str] = None
    parent_task_id: Optional[int] = None
    due_date: Optional[date] = None
    created_at: datetime


class TaskCreate(BaseModel):
    title: str
    agent_id: Optional[str] = None  # None = owned by you directly, not delegated to an agent
    project_id: Optional[str] = None
    role: str = ""
    status: str = "todo"
    kind: str = "task"  # task|bug
    severity: Optional[str] = None  # low|medium|high|critical — only meaningful when kind="bug"
    parent_task_id: Optional[int] = None  # None = top-level (WBS epic/work-package)
    due_date: Optional[date] = None  # human-set only, never invented


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    agent_id: Optional[str] = None
    project_id: Optional[str] = None
    status: Optional[str] = None
    blocked: Optional[bool] = None
    kind: Optional[str] = None
    severity: Optional[str] = None
    parent_task_id: Optional[int] = None
    due_date: Optional[date] = None


class ProjectRiskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    severity: str


class SupportCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: str
    reporter: str
    title: str
    description: str
    severity: str
    status: str
    linked_task_id: Optional[int] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class SupportCaseCreate(BaseModel):
    reporter: str
    title: str
    description: str = ""
    severity: str = "medium"


class SupportCaseUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[str] = None
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    phase: Optional[str] = None
    pct: Optional[int] = None
    done: Optional[int] = None
    total: Optional[int] = None
    blocked: Optional[int] = None
    pm_note: Optional[str] = None
    charter_objective: Optional[str] = None


class ProjectCreate(BaseModel):
    id: str  # slug, e.g. "sentinel" — chosen up front since nothing else keys off an autoincrement here
    name: str
    phase: str = "idea"
    charter_objective: str = ""


class ProjectNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: str
    task_id: Optional[int] = None
    title: str
    category: str
    body: str
    created_at: datetime
    updated_at: datetime


class ProjectNoteCreate(BaseModel):
    title: str
    category: str = "general"
    body: str
    task_id: Optional[int] = None


class ProjectNoteUpdate(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    category: Optional[str] = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    phase: str
    pct: int
    done: int
    total: int
    blocked: int
    tone: str
    pm_note: str
    charter_objective: str
    updated_at: datetime
    staff_ids: List[str] = []
    tasks: List[ProjectTaskOut] = []
    risks: List[ProjectRiskOut] = []


class ProposedTask(BaseModel):
    """A work item an approval will create for real the moment it's approved
    — the structured alternative to burying a task breakdown in prose that a
    human would otherwise have to manually transcribe into real tasks after
    signing off."""
    title: str
    agent_id: Optional[str] = None
    project_id: Optional[str] = None
    role: str = ""
    parent_task_id: Optional[int] = None
    due_date: Optional[date] = None


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_id: Optional[str] = None
    project_id: Optional[str] = None
    task_id: Optional[int] = None
    tag: str
    title: str
    sub: str
    justification: str
    tone: str
    urgent: bool
    status: str
    proposed_tasks: Optional[List[ProposedTask]] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    resolution_note: Optional[str] = None


class ApprovalCreate(BaseModel):
    agent_id: str
    project_id: Optional[str] = None
    task_id: Optional[int] = None
    title: str
    sub: str = ""
    justification: str = ""
    tag: str = ""
    tone: str = "amber"
    urgent: bool = False
    proposed_tasks: Optional[List[ProposedTask]] = None


class ApprovalResolve(BaseModel):
    resolution_note: Optional[str] = None


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    agent_id: Optional[str] = None
    approval_id: Optional[str] = None
    task_id: Optional[int] = None
    project_id: Optional[str] = None
    mono: str
    text: str
    agent_label: str
    tag: str
    tone: str
    created_at: datetime
    usage: Optional[dict] = None


class AuditEventCreate(BaseModel):
    text: str
    agent_id: Optional[str] = None
    tag: str = "self-report"
    tone: str = "org"


class MarketPluginOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    mono: str
    name: str
    category: str
    desc: str
    meta: str
    installed: bool
    tone: str


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    text: str
    created_at: datetime


class ChatMessageCreate(BaseModel):
    text: str


class BriefingStaffOut(BaseModel):
    agent_id: str
    name: str
    role: str


class ProjectBriefing(BaseModel):
    """Everything an agent (or Logos, answering a status question) needs to
    act or answer honestly on this project, assembled on demand from data
    that's already trusted elsewhere — no new fabrication surface, just a
    single read that saves every caller from re-deriving this by hand."""
    id: str
    name: str
    phase: str
    pct: int
    done: int
    total: int
    blocked: int
    updated_at: datetime
    charter_objective: str
    pm_note: str
    staff: List[BriefingStaffOut] = []
    tasks_todo: List[ProjectTaskOut] = []
    tasks_doing: List[ProjectTaskOut] = []
    tasks_done: List[ProjectTaskOut] = []
    risks: List[ProjectRiskOut] = []
    notes: List[ProjectNoteOut] = []
    open_approvals: List[ApprovalOut] = []
    recent_audit: List[AuditEventOut] = []
