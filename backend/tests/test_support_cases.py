def test_create_case_unknown_project_404(client):
    r = client.post("/api/support-cases/nope", json={"reporter": "Acme MSP", "title": "x"})
    assert r.status_code == 404


def test_create_case_invalid_severity_400(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "Acme MSP", "title": "x", "severity": "meh"})
    assert r.status_code == 400


def test_create_case_defaults(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "Acme MSP", "title": "Reports missing"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "open"
    assert body["severity"] == "medium"
    assert body["linked_task_id"] is None


def test_list_cases_filters_by_project(client, project_factory):
    project_factory(id="sentinel")
    project_factory(id="command")
    client.post("/api/support-cases/sentinel", json={"reporter": "A", "title": "x"})
    client.post("/api/support-cases/command", json={"reporter": "B", "title": "y"})
    r = client.get("/api/support-cases", params={"project_id": "sentinel"})
    assert len(r.json()) == 1
    assert r.json()[0]["reporter"] == "A"


def test_update_case_not_found_404(client):
    r = client.patch("/api/support-cases/9999", json={"status": "resolved"})
    assert r.status_code == 404


def test_update_case_invalid_status_400(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "A", "title": "x"})
    cid = r.json()["id"]
    r2 = client.patch(f"/api/support-cases/{cid}", json={"status": "vibing"})
    assert r2.status_code == 400


def test_update_case_no_fields_400(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "A", "title": "x"})
    cid = r.json()["id"]
    r2 = client.patch(f"/api/support-cases/{cid}", json={})
    assert r2.status_code == 400


def test_resolving_case_sets_resolved_at(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "A", "title": "x"})
    cid = r.json()["id"]
    assert r.json()["resolved_at"] is None
    r2 = client.patch(f"/api/support-cases/{cid}", json={"status": "resolved"})
    assert r2.status_code == 200
    assert r2.json()["resolved_at"] is not None


def test_create_bug_from_case(client, project_factory, db):
    from app import models
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "Acme MSP", "title": "Reports missing", "severity": "high"})
    cid = r.json()["id"]
    r2 = client.post(f"/api/support-cases/{cid}/create-bug")
    assert r2.status_code == 200
    task = r2.json()
    assert task["kind"] == "bug"
    assert task["severity"] == "high"
    assert "Acme MSP" in task["title"]

    case = db.get(models.SupportCase, cid)
    assert case.linked_task_id == task["id"]
    # creating a bug does not itself resolve the case
    assert case.status == "open"


def test_create_bug_from_case_not_found_404(client):
    r = client.post("/api/support-cases/9999/create-bug")
    assert r.status_code == 404


def test_create_bug_from_case_already_linked_400(client, project_factory):
    project_factory()
    r = client.post("/api/support-cases/sentinel", json={"reporter": "A", "title": "x"})
    cid = r.json()["id"]
    r2 = client.post(f"/api/support-cases/{cid}/create-bug")
    assert r2.status_code == 200
    r3 = client.post(f"/api/support-cases/{cid}/create-bug")
    assert r3.status_code == 400
    assert "already linked" in r3.json()["detail"]
