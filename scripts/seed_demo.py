"""Initialize database tables and seed OpsPilot demo topology, scenarios, and runbooks."""

from __future__ import annotations

import sys
from pathlib import Path

API_SRC = Path(__file__).resolve().parents[1] / "apps" / "api" / "src"
if str(API_SRC) not in sys.path:
    sys.path.insert(0, str(API_SRC))

from aegisops.config import get_settings  # noqa: E402
from aegisops.persistence.database import get_session_factory, init_db  # noqa: E402
from aegisops.retrieval.hybrid_search import seed_default_knowledge  # noqa: E402
from aegisops.simulator.engine import seed_topology_and_scenarios  # noqa: E402


def main() -> int:
    settings = get_settings()
    init_db(settings.database_url)
    with get_session_factory(settings.database_url)() as db:
        seed_topology_and_scenarios(db)
        docs_added = seed_default_knowledge(db)
    print(f"Seeded OpsPilot demo state cleanly (new knowledge docs added: {docs_added}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
