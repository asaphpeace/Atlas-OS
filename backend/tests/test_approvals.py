def test_create_approval_unknown_agent_404(client):
    r = client.post("/api/approvals", json={"agent_id": "ghost", "title": "x"})
    assert r.status_code == 404


def test_create_approval_minimal(client, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    r = client.post("/api/approvals", json={"agent_id": "logos", "title": "Ship it", "justification": "because"})
    assert r.status_code == 200
    assert r.json()["status"] == "pending"


def test_create_approval_proposed_tasks_bad_project_404(client, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    r = client.post("/api/approvals", json={
        "agent_id": "logos", "title": "x", "justification": "y",
        "proposed_tasks": [{"title": "sub", "project_id": "nope"}],
    })
    assert r.status_code == 404


def test_create_approval_proposed_tasks_bad_agent_404(client, agent_factory, project_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    project_factory()
    r = client.post("/api/approvals", json={
        "agent_id": "logos", "title": "x", "justification": "y",
        "proposed_tasks": [{"title": "sub", "project_id": "sentinel", "agent_id": "ghost"}],
    })
    assert r.status_code == 404


def test_create_approval_proposed_tasks_bad_parent_404(client, agent_factory, project_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    project_factory()
    r = client.post("/api/approvals", json={
        "agent_id": "logos", "title": "x", "justification": "y",
        "proposed_tasks": [{"title": "sub", "project_id": "sentinel", "parent_task_id": 9999}],
    })
    assert r.status_code == 404


def test_approve_nonexistent_404(client):
    r = client.post("/api/approvals/ghost-id/approve", json={})
    assert r.status_code == 404


def test_double_resolve_rejected(client, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    r = client.post("/api/approvals", json={"agent_id": "logos", "title": "x", "justification": "y"})
    aid = r.json()["id"]
    r1 = client.post(f"/api/approvals/{aid}/approve", json={})
    assert r1.status_code == 200
    r2 = client.post(f"/api/approvals/{aid}/reject", json={})
    assert r2.status_code == 404  # already resolved, not pending anymore


def test_approve_materializes_proposed_tasks(client, agent_factory, project_factory, db):
    from app import models
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    agent_factory(id="content", name="Content Writer")
    project_factory()

    r = client.post("/api/approvals", json={
        "agent_id": "logos", "title": "Weekly list", "justification": "y",
        "proposed_tasks": [
            {"title": "sub A", "project_id": "sentinel"},
            {"title": "sub B", "project_id": "sentinel", "agent_id": "content"},
        ],
    })
    aid = r.json()["id"]
    r2 = client.post(f"/api/approvals/{aid}/approve", json={"resolution_note": "go"})
    assert r2.status_code == 200

    tasks = db.query(models.ProjectTask).filter(models.ProjectTask.project_id == "sentinel").all()
    titles = {t.title for t in tasks}
    assert "sub A" in titles
    assert "sub B" in titles
    subB = next(t for t in tasks if t.title == "sub B")
    assert subB.agent_id == "content"

    materialized_event = db.query(models.AuditEvent).filter(models.AuditEvent.tag == "materialized").first()
    assert materialized_event is not None
    assert "Materialized 2 task(s)" in materialized_event.text


def test_reject_does_not_materialize_proposed_tasks(client, agent_factory, project_factory, db):
    from app import models
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    project_factory()
    r = client.post("/api/approvals", json={
        "agent_id": "logos", "title": "Weekly list", "justification": "y",
        "proposed_tasks": [{"title": "sub A", "project_id": "sentinel"}],
    })
    aid = r.json()["id"]
    r2 = client.post(f"/api/approvals/{aid}/reject", json={"resolution_note": "not yet"})
    assert r2.status_code == 200
    tasks = db.query(models.ProjectTask).filter(models.ProjectTask.project_id == "sentinel").all()
    assert len(tasks) == 0


def test_reject_posts_feedback_into_agents_own_chat_thread(client, agent_factory, db):
    """Regression test: rejecting used to only write an audit line the
    proposing agent never sees. It must now land in that agent's own thread."""
    from app import models
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    r = client.post("/api/approvals", json={"agent_id": "logos", "title": "Weekly list", "justification": "y"})
    aid = r.json()["id"]
    r2 = client.post(f"/api/approvals/{aid}/reject", json={"resolution_note": "too vague"})
    assert r2.status_code == 200

    thread = db.query(models.ChatThread).filter(models.ChatThread.context == "cos").first()
    assert thread is not None
    msgs = db.query(models.ChatMessage).filter(models.ChatMessage.thread_id == thread.id).all()
    assert len(msgs) == 1
    assert "rejected" in msgs[0].text
    assert "too vague" in msgs[0].text


def test_reject_no_feedback_message_for_non_chat_agent(client, agent_factory, db):
    """A department agent (not Logos/Atlas) has no chat thread to post into —
    make sure this doesn't error, it should just skip the feedback step."""
    from app import models
    agent_factory(id="content", name="Content Writer")
    r = client.post("/api/approvals", json={"agent_id": "content", "title": "x", "justification": "y"})
    aid = r.json()["id"]
    r2 = client.post(f"/api/approvals/{aid}/reject", json={})
    assert r2.status_code == 200
    assert db.query(models.ChatThread).count() == 0
