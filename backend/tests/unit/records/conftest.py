import pytest

import pg_support


@pytest.fixture(autouse=True, scope="session")
def _own_schema():
    """Our own Postgres schema, fresh for this run (skipped when no database)."""
    if pg_support.reachable() is None:
        pg_support.prepare()
