"""Tests for the LLM tool-dispatch layer. The Anthropic client itself is
mocked throughout — these tests are about our control flow (tool registry,
the tool-use loop, max_tokens handling, the is_human guard) not about
whether the real model produces good text, which isn't something a unit
test can meaningfully assert anyway."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app import llm_agents


def _text_block(text):
    return SimpleNamespace(type="text", text=text)


def _tool_block(name, tool_input, block_id="tool_1"):
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input=tool_input)


def _resp(stop_reason, content, usage=None):
    if usage is None:
        usage = SimpleNamespace(input_tokens=10, output_tokens=10, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return SimpleNamespace(stop_reason=stop_reason, content=content, usage=usage)


class _FakeStream:
    """execute_task now drives requests through client.messages.stream(...)
    instead of .create() (needed once EXEC_MAX_TOKENS went well above the
    non-streaming safety ceiling) — this stands in for the context manager
    the real SDK returns, with no thinking/text deltas since these tests
    only care about the final message and the tool-use control flow."""

    def __init__(self, final_message):
        self._final = final_message

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def __iter__(self):
        return iter(())

    def get_final_message(self):
        return self._final


# --- usd cost math ---

def test_usd_cost_uses_current_price_per_mtok_for_input_and_output():
    price = llm_agents._sonnet5_price_per_mtok()
    usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    assert llm_agents._usd_cost(usage) == round(price["input"] + price["output"], 6)


def test_usd_cost_applies_cache_read_and_write_multipliers():
    price = llm_agents._sonnet5_price_per_mtok()
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000}
    expected = round(price["input"] * 0.1 + price["input"] * 1.25, 6)
    assert llm_agents._usd_cost(usage) == expected


def test_usd_cost_zero_usage_is_zero():
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    assert llm_agents._usd_cost(usage) == 0.0


# --- per-role tool registry ---

def test_tools_for_agent_returns_only_registered_tools():
    tools = llm_agents._tools_for_agent("thinktank")
    assert [t["name"] for t in tools] == ["create_project"]


def test_tools_for_agent_unregistered_role_gets_nothing():
    tools = llm_agents._tools_for_agent("content")
    assert tools == []


def test_tools_for_agent_unknown_id_gets_nothing():
    tools = llm_agents._tools_for_agent("totally-made-up-id")
    assert tools == []


def test_registry_names_all_resolve_to_real_tools():
    """Every tool name in the registry must actually exist in TOOLS — a typo
    here would silently give an agent zero tools instead of erroring."""
    all_names = {t["name"] for t in llm_agents.TOOLS}
    for role, names in llm_agents.TOOL_REGISTRY_BY_ROLE.items():
        for n in names:
            assert n in all_names, f"{role} registers unknown tool {n!r}"


# --- execute_task: guards that must never spend a real API call ---

def test_execute_task_no_agent_never_calls_model(db, agent_factory, task_factory):
    from fastapi import HTTPException
    t = task_factory(agent_id=None)
    with patch.object(llm_agents, "Anthropic") as mock_anthropic:
        with pytest.raises(HTTPException):
            llm_agents.execute_task(t.id, db)
        mock_anthropic.assert_not_called()


def test_execute_task_human_agent_never_calls_model(db, agent_factory, project_factory, task_factory):
    from fastapi import HTTPException
    agent_factory(id="founder", name="Asaph", is_human=True, is_orchestrator=True)
    project_factory()
    t = task_factory(agent_id="founder", project_id="sentinel")
    with patch.object(llm_agents, "Anthropic") as mock_anthropic:
        with pytest.raises(HTTPException) as exc:
            llm_agents.execute_task(t.id, db)
        mock_anthropic.assert_not_called()
    assert "real person" in str(exc.value.detail)


# --- execute_task: max_tokens must discard, never silently succeed ---

def test_execute_task_max_tokens_raises_and_leaves_task_doing(db, agent_factory, project_factory, task_factory, monkeypatch):
    from fastapi import HTTPException
    agent_factory(id="content", name="Content Writer")
    project_factory()
    t = task_factory(agent_id="content", project_id="sentinel")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: _FakeStream(_resp("max_tokens", []))))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        with pytest.raises(HTTPException) as exc:
            llm_agents.execute_task(t.id, db)
    assert "ran out of room" in exc.value.detail

    from app import models
    fresh = db.get(models.ProjectTask, t.id)
    assert fresh.status == "doing"  # started, never falsely completed


def test_execute_task_no_api_key_raises(db, agent_factory, project_factory, task_factory, monkeypatch):
    from fastapi import HTTPException
    agent_factory(id="content", name="Content Writer")
    project_factory()
    t = task_factory(agent_id="content", project_id="sentinel")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(HTTPException) as exc:
        llm_agents.execute_task(t.id, db)
    assert "API_KEY" in exc.value.detail


# --- execute_task: the tool loop actually dispatches real tool calls ---

def test_execute_task_dispatches_create_project_tool_call(db, agent_factory, project_factory, task_factory, monkeypatch):
    """Think Tank calling create_project mid-task must result in a real
    Project row — not just text describing one."""
    from app import models
    agent_factory(id="thinktank", name="Think Tank")
    project_factory(id="atlas-os", name="Atlas OS")
    t = task_factory(title="Generate ideas", agent_id="thinktank", project_id="atlas-os")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    calls = iter([
        _resp("tool_use", [_tool_block("create_project", {
            "id": "new-thing", "name": "New Thing", "charter_objective": "Do the thing",
        })]),
        _resp("end_turn", [_text_block("Created New Thing as a real project.")]),
    ])
    fake_client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: _FakeStream(next(calls))))

    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        note = llm_agents.execute_task(t.id, db)

    assert db.get(models.Project, "new-thing") is not None
    fresh_task = db.get(models.ProjectTask, t.id)
    assert fresh_task.status == "done"
    assert "Created New Thing" in note.body


# --- execute_task: real token/thinking spend lands on the "done" audit event ---

def test_execute_task_persists_usage_on_done_audit_event(db, agent_factory, project_factory, task_factory, monkeypatch):
    """Cost-visibility work: real usage numbers must land on the AuditEvent
    that marks the task done, not just in backend logs — that's what the
    Audit Log usage view actually reads."""
    from app import models
    agent_factory(id="content", name="Content Writer")
    project_factory()
    t = task_factory(agent_id="content", project_id="sentinel")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    usage = SimpleNamespace(input_tokens=100, output_tokens=200, cache_read_input_tokens=5, cache_creation_input_tokens=7)
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        stream=lambda **kw: _FakeStream(_resp("end_turn", [_text_block("Real deliverable.")], usage=usage))
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        llm_agents.execute_task(t.id, db)

    event = (
        db.query(models.AuditEvent)
        .filter(models.AuditEvent.task_id == t.id, models.AuditEvent.tag == "status")
        .order_by(models.AuditEvent.id.desc())
        .first()
    )
    assert event is not None and event.usage is not None
    assert event.usage["input_tokens"] == 100
    assert event.usage["output_tokens"] == 200
    assert event.usage["cache_read_input_tokens"] == 5
    assert event.usage["cache_creation_input_tokens"] == 7
    # Not an exact value on purpose — Sonnet 5 intro pricing lapses on a real
    # calendar date this codebase branches on; asserting a hardcoded number
    # would silently start failing the day that pricing changes.
    assert isinstance(event.usage["usd_cost"], float)
    assert event.usage["usd_cost"] > 0
    assert event.usage["model"] == llm_agents.MODEL
    assert event.usage["effort"] == llm_agents._effort_for_agent("content")
    assert event.usage["iterations"] == 1


def test_execute_task_no_tools_never_passes_tools_kwarg(db, agent_factory, project_factory, task_factory, monkeypatch):
    """Content Writer has no registered tools — the create() call must not
    even include an (empty) tools kwarg, matching pre-registry behavior."""
    agent_factory(id="content", name="Content Writer")
    project_factory()
    t = task_factory(agent_id="content", project_id="sentinel")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    seen_kwargs = {}

    def fake_stream(**kwargs):
        seen_kwargs.update(kwargs)
        return _FakeStream(_resp("end_turn", [_text_block("Here is the content.")]))

    fake_client = SimpleNamespace(messages=SimpleNamespace(stream=fake_stream))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        llm_agents.execute_task(t.id, db)

    assert "tools" not in seen_kwargs


def test_execute_task_too_many_tool_iterations_raises(db, agent_factory, project_factory, task_factory, monkeypatch):
    """An agent that keeps calling tools forever without ever finishing must
    error out rather than loop forever or silently return nothing."""
    from fastapi import HTTPException
    agent_factory(id="thinktank", name="Think Tank")
    project_factory(id="atlas-os", name="Atlas OS")
    t = task_factory(agent_id="thinktank", project_id="atlas-os")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    counter = {"n": 0}

    def fake_stream(**kwargs):
        counter["n"] += 1
        return _FakeStream(_resp("tool_use", [_tool_block("create_project", {
            "id": f"proj-{counter['n']}", "name": "X", "charter_objective": "y",
        })]))

    fake_client = SimpleNamespace(messages=SimpleNamespace(stream=fake_stream))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        with pytest.raises(HTTPException) as exc:
            llm_agents.execute_task(t.id, db)
    assert "too many tool calls" in exc.value.detail
    assert counter["n"] == llm_agents.MAX_TOOL_ITERATIONS


def test_execute_task_empty_output_raises(db, agent_factory, project_factory, task_factory, monkeypatch):
    agent_factory(id="content", name="Content Writer")
    project_factory()
    t = task_factory(agent_id="content", project_id="sentinel")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: _FakeStream(_resp("end_turn", [_text_block("   ")]))))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            llm_agents.execute_task(t.id, db)
    assert "no actual content" in exc.value.detail


# --- get_reply: real chat spend is now tracked, not a black hole ---

def test_get_reply_logs_chat_usage_as_audit_event(db, agent_factory, monkeypatch):
    from app import models
    agent_factory(id="atlas", name="Atlas", is_orchestrator=True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    usage = SimpleNamespace(input_tokens=500, output_tokens=80, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("2 pending approvals right now.")], usage=usage)
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        llm_agents.get_reply("atlas", "what's pending?", [], db)

    event = (
        db.query(models.AuditEvent)
        .filter(models.AuditEvent.agent_id == "atlas", models.AuditEvent.tag == "chat")
        .order_by(models.AuditEvent.id.desc())
        .first()
    )
    assert event is not None and event.usage is not None
    assert event.usage["input_tokens"] == 500
    assert event.usage["output_tokens"] == 80
    assert event.usage["iterations"] == 1
    assert event.usage["usd_cost"] > 0


def test_get_reply_logs_no_audit_event_without_api_key(db, monkeypatch):
    from app import models
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    llm_agents.get_reply("atlas", "hi", [], db)
    assert db.query(models.AuditEvent).filter(models.AuditEvent.tag == "chat").count() == 0


# --- get_reply: mechanical backstop against fabricated "approval proposed" claims ---
# Regression coverage for a real production incident: Atlas replied "Approval
# proposed (id `f21a2ee6`)" (and later `bd4a2536`) on turns where stop_reason was
# "end_turn" on the very first API call — i.e. propose_approval was never called.
# The system prompt already said never to do this; it did it anyway, twice.

def test_get_reply_blocks_fabricated_approval_claim_with_no_tool_call(db, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("Approval proposed (id `f21a2ee6`), pending your sign-off. 9 tasks queued.")])
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("atlas", "send it for approval", [], db)
    assert "never actually called the tool" in reply
    assert "f21a2ee6" not in reply


def test_get_reply_allows_real_approval_claim_after_real_tool_call(db, agent_factory, monkeypatch):
    agent_factory(id="atlas", name="Atlas", is_orchestrator=True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    calls = iter([
        _resp("tool_use", [_tool_block("propose_approval", {"title": "Ship it", "justification": "because"})]),
        _resp("end_turn", [_text_block("Approval proposed and pending your sign-off.")]),
    ])
    fake_client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: next(calls)))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("atlas", "send it for approval", [], db)
    assert "pending your sign-off" in reply
    assert "never actually called" not in reply


def test_get_reply_does_not_block_unrelated_text_mentioning_approval(db, monkeypatch):
    """The guard must be narrow — a reply that merely discusses approvals
    (without claiming one was just proposed/created) shouldn't get caught."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("You have 2 pending approvals waiting on Sentinel right now.")])
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("atlas", "what's pending?", [], db)
    assert "pending approvals" in reply


def test_get_reply_blocks_fabricated_task_claim_with_no_tool_call(db, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("Task #41 created and assigned to Content Writer.")])
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("logos", "create the task", [], db)
    assert "never actually called the tool" in reply


def test_get_reply_blocks_fabricated_project_claim_with_no_tool_call(db, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("Created a new project called Mechanic OS for this.")])
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("logos", "start the new project", [], db)
    assert "never actually called the tool" in reply


def test_get_reply_does_not_block_a_task_recommendation(db, monkeypatch):
    """Narrow-scope check: recommending an action in the future tense must
    not be caught, only a claim that it already happened."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: _resp("end_turn", [_text_block("I'd suggest assigning task #41 to Content Writer once you confirm.")])
    ))
    with patch.object(llm_agents, "Anthropic", return_value=fake_client):
        reply = llm_agents.get_reply("logos", "what should we do?", [], db)
    assert "never actually called the tool" not in reply


# --- leaked pseudo-XML tool-call syntax ---
# Regression coverage for a real corrupted row: one approval's justification
# field ended up containing literal `</justification>\n<parameter name="proposed_tasks">`
# text — the model reverting to the old prompted-tool-use XML convention inside
# a string value under the strain of a large, complex call.

def test_execute_tool_rejects_leaked_parameter_tag(db, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    result = llm_agents._execute_tool("propose_approval", {
        "title": "x",
        "justification": 'Some real reasoning.</justification>\n<parameter name="proposed_tasks">[]',
    }, "logos", db)
    assert "error" in result
    assert "malformed" in result["error"]

    from app import models
    assert db.query(models.Approval).count() == 0  # nothing got persisted


def test_execute_tool_rejects_leaked_invoke_tag(db, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    result = llm_agents._execute_tool("create_task", {
        "title": "Do a thing</invoke><invoke name=\"create_task\">",
    }, "logos", db)
    assert "error" in result


def test_execute_tool_allows_normal_text_with_no_leaked_syntax(db, agent_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    result = llm_agents._execute_tool("create_task", {"title": "A perfectly normal task title"}, "logos", db)
    assert "error" not in result


# --- proposed_tasks size cap ---

def test_create_approval_rejects_more_than_five_proposed_tasks(client, agent_factory, project_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    project_factory()
    proposed = [{"title": f"item {i}", "project_id": "sentinel"} for i in range(6)]
    r = client.post("/api/approvals", json={"agent_id": "logos", "title": "x", "justification": "y", "proposed_tasks": proposed})
    assert r.status_code == 400
    assert "Split this into multiple" in r.json()["detail"]


def test_create_approval_allows_exactly_five_proposed_tasks(client, agent_factory, project_factory):
    agent_factory(id="logos", name="Logos", is_orchestrator=True)
    project_factory()
    proposed = [{"title": f"item {i}", "project_id": "sentinel"} for i in range(5)]
    r = client.post("/api/approvals", json={"agent_id": "logos", "title": "x", "justification": "y", "proposed_tasks": proposed})
    assert r.status_code == 200
