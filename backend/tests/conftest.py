import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app import models
from app.main import app

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def _enable_fk(dbapi_conn, _):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = TestSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    def _override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def agent_factory(db):
    def _make(id="content", name="Content Writer", role="Marketing", is_orchestrator=False,
              is_human=False, autonomy="supervised", auto_execute=False):
        a = models.Agent(
            id=id, mono=id[:3].upper(), name=name, role=role,
            is_orchestrator=is_orchestrator, is_human=is_human,
            autonomy=autonomy, auto_execute=auto_execute,
        )
        db.add(a)
        db.commit()
        db.refresh(a)
        return a
    return _make


@pytest.fixture()
def project_factory(db):
    def _make(id="sentinel", name="Sentinel", phase="build"):
        p = models.Project(id=id, name=name, phase=phase)
        db.add(p)
        db.commit()
        db.refresh(p)
        return p
    return _make


@pytest.fixture()
def task_factory(db):
    def _make(title="A task", project_id=None, agent_id=None, status="todo", kind="task", severity=None, parent_task_id=None):
        t = models.ProjectTask(
            title=title, project_id=project_id, agent_id=agent_id,
            status=status, kind=kind, severity=severity, parent_task_id=parent_task_id,
        )
        db.add(t)
        db.commit()
        db.refresh(t)
        return t
    return _make
