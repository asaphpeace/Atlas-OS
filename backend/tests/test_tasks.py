import pytest


def test_create_task_minimal(client, project_factory):
    project_factory()
    r = client.post("/api/tasks", json={"title": "Do a thing"})
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Do a thing"
    assert body["status"] == "todo"
    assert body["kind"] == "task"
    assert body["agent_id"] is None
    assert body["project_id"] is None


def test_create_task_unknown_agent_404(client):
    r = client.post("/api/tasks", json={"title": "x", "agent_id": "nope"})
    assert r.status_code == 404


def test_create_task_unknown_project_404(client, agent_factory):
    agent_factory()
    r = client.post("/api/tasks", json={"title": "x", "project_id": "nope", "agent_id": "content"})
    assert r.status_code == 404


def test_create_task_invalid_status_400(client):
    r = client.post("/api/tasks", json={"title": "x", "status": "in-limbo"})
    assert r.status_code == 400


def test_create_task_invalid_kind_400(client):
    r = client.post("/api/tasks", json={"title": "x", "kind": "feature-request"})
    assert r.status_code == 400


def test_create_task_invalid_severity_400(client):
    r = client.post("/api/tasks", json={"title": "x", "kind": "bug", "severity": "catastrophic"})
    assert r.status_code == 400


def test_create_bug_task_with_severity(client, project_factory):
    project_factory()
    r = client.post("/api/tasks", json={"title": "Real bug", "project_id": "sentinel", "kind": "bug", "severity": "high"})
    assert r.status_code == 200
    assert r.json()["kind"] == "bug"
    assert r.json()["severity"] == "high"


def test_create_task_unknown_parent_404(client):
    r = client.post("/api/tasks", json={"title": "x", "parent_task_id": 9999})
    assert r.status_code == 404


def test_create_task_with_valid_parent(client, project_factory, task_factory):
    project_factory()
    parent = task_factory(title="Parent", project_id="sentinel")
    r = client.post("/api/tasks", json={"title": "Child", "project_id": "sentinel", "parent_task_id": parent.id})
    assert r.status_code == 200
    assert r.json()["parent_task_id"] == parent.id


# --- attribution: who does the audit trail say did this? ---

def test_create_task_assigned_no_initiator_says_you(client, agent_factory, db):
    from app import models
    agent_factory()
    r = client.post("/api/tasks", json={"title": "x", "agent_id": "content"})
    assert r.status_code == 200
    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "You assigned" in ev.text
    assert "assigned by you" in ev.agent_label


def test_create_task_founder_owned_no_agent_says_you(client, db):
    from app import models
    r = client.post("/api/tasks", json={"title": "founder task"})
    assert r.status_code == 200
    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "You added" in ev.text
    assert ev.agent_label == "owned by you"


# --- update / reassignment ---

def test_update_task_not_found_404(client):
    r = client.patch("/api/tasks/9999", json={"status": "done"})
    assert r.status_code == 404


def test_update_task_no_fields_400(client, task_factory):
    t = task_factory()
    r = client.patch(f"/api/tasks/{t.id}", json={})
    assert r.status_code == 400


def test_update_task_invalid_status_400(client, task_factory):
    t = task_factory()
    r = client.patch(f"/api/tasks/{t.id}", json={"status": "sideways"})
    assert r.status_code == 400


def test_update_task_reassign_unknown_agent_404(client, task_factory):
    t = task_factory()
    r = client.patch(f"/api/tasks/{t.id}", json={"agent_id": "ghost"})
    assert r.status_code == 404


def test_reassign_self_parent_rejected(client, task_factory):
    t = task_factory()
    r = client.patch(f"/api/tasks/{t.id}", json={"parent_task_id": t.id})
    assert r.status_code == 400
    assert "own parent" in r.json()["detail"]


def test_reassign_parent_cycle_rejected(client, task_factory):
    a = task_factory(title="A")
    b = task_factory(title="B", parent_task_id=a.id)
    # Trying to make A a child of B, its own descendant, would create a cycle
    r = client.patch(f"/api/tasks/{a.id}", json={"parent_task_id": b.id})
    assert r.status_code == 400
    assert "cycle" in r.json()["detail"]


def test_reassignment_audit_attributes_to_the_real_agent_not_you(client, agent_factory, db):
    """Regression test for the bug found this session: reassignment audit text
    was hardcoded to 'reassigned by you' even when an agent (Logos) actually
    did it via the reassign_task tool."""
    from app import models
    agent_factory(id="content", name="Content Writer")
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    t = models.ProjectTask(title="x", agent_id=None)
    db.add(t)
    db.commit()
    db.refresh(t)

    from app.routers.tasks import update_task_record
    from app import schemas
    update_task_record(t.id, schemas.TaskUpdate(agent_id="content"), db, initiated_by="logos")

    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "Logos reassigned" in ev.text
    assert "reassigned by Logos" in ev.agent_label
    assert "by you" not in ev.agent_label


def test_reassignment_unassign_by_agent_says_unassigned_by_agent(client, agent_factory, db):
    from app import models
    from app.routers.tasks import create_task_record, update_task_record
    from app import schemas
    agent_factory(id="content", name="Content Writer")
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    t = create_task_record(schemas.TaskCreate(title="x", agent_id="content"), db)
    update_task_record(t.id, schemas.TaskUpdate(agent_id=None), db, initiated_by="logos")
    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "Logos unassigned" in ev.text
    assert ev.agent_label == "unassigned by Logos"


def test_status_change_is_audited(client, task_factory, db):
    from app import models
    t = task_factory()
    r = client.patch(f"/api/tasks/{t.id}", json={"status": "doing"})
    assert r.status_code == 200
    ev = db.query(models.AuditEvent).filter(models.AuditEvent.tag == "status").order_by(models.AuditEvent.id.desc()).first()
    assert ev is not None
    assert "marked doing" in ev.text


def test_no_op_status_change_not_double_counted(client, task_factory, db):
    """Setting status to what it already is should not log a spurious status-change event."""
    from app import models
    t = task_factory(status="doing")
    before = db.query(models.AuditEvent).count()
    r = client.patch(f"/api/tasks/{t.id}", json={"status": "doing", "blocked": True})
    assert r.status_code == 200
    after = db.query(models.AuditEvent).count()
    assert after == before  # blocked isn't audited, and status didn't change


# --- is_human safety guard (execute) ---

def test_execute_task_no_agent_400(client, task_factory):
    t = task_factory(agent_id=None)
    r = client.post(f"/api/tasks/{t.id}/execute")
    assert r.status_code == 400


def test_execute_task_no_project_400(client, agent_factory, task_factory):
    agent_factory()
    t = task_factory(agent_id="content", project_id=None)
    r = client.post(f"/api/tasks/{t.id}/execute")
    assert r.status_code == 400


def test_execute_task_refuses_for_human_agent(client, agent_factory, project_factory, task_factory):
    """A task assigned to a real person (is_human=True) must never be run
    through the LLM — that would fabricate output as if it were that person."""
    agent_factory(id="founder", name="Asaph", is_human=True, is_orchestrator=True)
    project_factory()
    t = task_factory(agent_id="founder", project_id="sentinel")
    r = client.post(f"/api/tasks/{t.id}/execute")
    assert r.status_code == 400
    assert "real person" in r.json()["detail"]
    # and the task must not have been silently marked done
    tr = client.get("/api/tasks").json()
    assert next(x for x in tr if x["id"] == t.id)["status"] == "todo"
