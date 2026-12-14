"""Pytest fixtures for isolated database, checkpointer, and API client tests."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from aegisops.main import create_app
from aegisops.orchestration.graph import build_checkpointer, compile_incident_graph
from aegisops.persistence.database import Base, get_db, get_engine, get_session_factory
from aegisops.persistence.redis_client import InMemoryCoordinationStore, get_coordination_store
from aegisops.retrieval.hybrid_search import seed_default_knowledge
from aegisops.simulator.engine import seed_topology_and_scenarios


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, object], None, None]:
    db_file = tmp_path / "test_aegisops.db"
    ckpt_file = tmp_path / "test_checkpoints.db"
    db_url = f"sqlite+pysqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("REDIS_URL", "memory://")
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("PRODUCTION_EXECUTION_ENABLED", "false")

    from aegisops.config import get_settings

    get_settings.cache_clear()
    get_engine.cache_clear()
    get_coordination_store.cache_clear()

    engine = get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    session_factory = get_session_factory(db_url)
    with session_factory() as s:
        seed_topology_and_scenarios(s)
        seed_default_knowledge(s)

    saver = build_checkpointer(str(ckpt_file))
    graph = compile_incident_graph(checkpointer=saver)

    # Patch default checkpointer getter so API routes use this isolated checkpointer
    import aegisops.api.routes as routes_mod

    monkeypatch.setattr(routes_mod, "compile_incident_graph", lambda checkpointer=None: graph)

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    yield {
        "app": app,
        "client": TestClient(app),
        "db_url": db_url,
        "ckpt_file": ckpt_file,
        "session_factory": session_factory,
        "graph": graph,
        "store": InMemoryCoordinationStore(),
    }

    app.dependency_overrides.clear()
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_coordination_store.cache_clear()
