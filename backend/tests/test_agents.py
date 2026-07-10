def test_toggle_pause_not_found_404(client):
    r = client.post("/api/agents/ghost/toggle-pause")
    assert r.status_code == 404


def test_toggle_pause_flips(client, agent_factory):
    agent_factory()
    r = client.post("/api/agents/content/toggle-pause")
    assert r.status_code == 200
    assert r.json()["paused"] is True
    r2 = client.post("/api/agents/content/toggle-pause")
    assert r2.json()["paused"] is False


def test_auto_execute_requires_high_autonomy(client, agent_factory):
    agent_factory(id="content", autonomy="supervised")
    r = client.post("/api/agents/content/toggle-auto-execute")
    assert r.status_code == 400
    assert "high" in r.json()["detail"]


def test_auto_execute_toggles_when_high_autonomy(client, agent_factory):
    agent_factory(id="content", autonomy="high")
    r = client.post("/api/agents/content/toggle-auto-execute")
    assert r.status_code == 200
    assert r.json()["auto_execute"] is True


def test_auto_execute_refused_for_human_agent(client, agent_factory):
    """A real person can never be put on auto-execute — there's nothing to
    execute, and the toggle existing at all would invite confusion."""
    agent_factory(id="founder", name="Asaph", is_human=True, is_orchestrator=True, autonomy="high")
    r = client.post("/api/agents/founder/toggle-auto-execute")
    assert r.status_code == 400
    assert "real person" in r.json()["detail"]


def test_dropping_autonomy_forces_auto_execute_off(client, agent_factory, db):
    from app import models
    agent_factory(id="content", autonomy="high", auto_execute=True)
    r = client.post("/api/agents/content/toggle-autonomy")
    assert r.status_code == 200
    body = r.json()
    assert body["autonomy"] == "supervised"
    assert body["auto_execute"] is False
    # verify it actually persisted, not just returned
    fresh = db.get(models.Agent, "content")
    assert fresh.auto_execute is False


def test_toggle_autonomy_not_found_404(client):
    r = client.post("/api/agents/ghost/toggle-autonomy")
    assert r.status_code == 404


def test_get_agent_detail_not_found_404(client):
    r = client.get("/api/agents/ghost")
    assert r.status_code == 404


def test_list_agents_returns_all(client, agent_factory):
    agent_factory(id="content")
    agent_factory(id="pmm", name="Product Marketer")
    r = client.get("/api/agents")
    assert r.status_code == 200
    ids = {a["id"] for a in r.json()}
    assert {"content", "pmm"} <= ids
