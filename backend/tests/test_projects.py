def test_create_project_minimal(client):
    r = client.post("/api/projects", json={"id": "mechanic-os", "name": "Mechanic OS"})
    assert r.status_code == 200
    body = r.json()
    assert body["phase"] == "idea"
    assert body["pct"] == 0
    assert body["done"] == 0
    assert body["total"] == 0
    assert body["blocked"] == 0


def test_create_project_duplicate_id_409(client, project_factory):
    project_factory(id="sentinel")
    r = client.post("/api/projects", json={"id": "sentinel", "name": "Sentinel again"})
    assert r.status_code == 409


def test_create_project_invalid_phase_400(client):
    r = client.post("/api/projects", json={"id": "x", "name": "X", "phase": "moonshot"})
    assert r.status_code == 400


def test_create_project_attributes_to_agent_when_initiated(db, agent_factory):
    from app import models, schemas
    from app.routers.projects import create_project_record
    agent_factory(id="thinktank", name="Think Tank")
    p = create_project_record(schemas.ProjectCreate(id="cortex", name="Cortex", charter_objective="x"), db, initiated_by="thinktank")
    assert p.id == "cortex"
    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "Think Tank created project" in ev.text
    assert ev.agent_label == "Think Tank · on your behalf"


def test_create_project_attributes_to_you_when_no_initiator(db):
    from app import models, schemas
    from app.routers.projects import create_project_record
    create_project_record(schemas.ProjectCreate(id="cortex", name="Cortex"), db)
    ev = db.query(models.AuditEvent).order_by(models.AuditEvent.id.desc()).first()
    assert "You onboarded project" in ev.text
    assert ev.agent_label == "owned by you"


def test_get_project_not_found_404(client):
    r = client.get("/api/projects/nope")
    assert r.status_code == 404


def test_update_project_no_fields_400(client, project_factory):
    project_factory()
    r = client.patch("/api/projects/sentinel", json={})
    assert r.status_code == 400


def test_update_project_not_found_404(client):
    r = client.patch("/api/projects/nope", json={"pct": 50})
    assert r.status_code == 404


def test_briefing_not_found_returns_404(client):
    r = client.get("/api/projects/nope/briefing")
    assert r.status_code == 404


def test_briefing_groups_tasks_by_status(client, project_factory, task_factory):
    project_factory()
    task_factory(title="todo one", project_id="sentinel", status="todo")
    task_factory(title="doing one", project_id="sentinel", status="doing")
    task_factory(title="done one", project_id="sentinel", status="done")
    r = client.get("/api/projects/sentinel/briefing")
    assert r.status_code == 200
    body = r.json()
    assert len(body["tasks_todo"]) == 1
    assert len(body["tasks_doing"]) == 1
    assert len(body["tasks_done"]) == 1


# --- notes ---

def test_create_note_unknown_project_404(client):
    r = client.post("/api/projects/nope/notes", json={"title": "x", "body": "y"})
    assert r.status_code == 404


def test_create_note_unknown_task_404(client, project_factory):
    project_factory()
    r = client.post("/api/projects/sentinel/notes", json={"title": "x", "body": "y", "task_id": 9999})
    assert r.status_code == 404


def test_create_and_update_note_round_trip(client, project_factory):
    project_factory()
    r = client.post("/api/projects/sentinel/notes", json={"title": "Plan v1", "body": "draft"})
    assert r.status_code == 200
    note_id = r.json()["id"]

    r2 = client.patch(f"/api/projects/sentinel/notes/{note_id}", json={"body": "revised draft"})
    assert r2.status_code == 200
    assert r2.json()["body"] == "revised draft"
    assert r2.json()["id"] == note_id  # same note, not a new one


def test_update_note_wrong_project_404(client, project_factory):
    project_factory(id="sentinel")
    project_factory(id="command")
    r = client.post("/api/projects/sentinel/notes", json={"title": "x", "body": "y"})
    note_id = r.json()["id"]
    r2 = client.patch(f"/api/projects/command/notes/{note_id}", json={"body": "z"})
    assert r2.status_code == 404
