"""Which Postgres database an adapter connects to, and when it may empty it.

Shared by the record store and the audit log, so both read the options the
same way: `dsn`, or `dsn_env` (default DATABASE_URL), and `database` to name
another database on the same server.
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlsplit, urlunsplit

DEFAULT_DSN = "postgresql://localhost:5432/homecare"


def resolve_dsn(options: dict[str, Any]) -> str:
    dsn_env = options.get("dsn_env", "DATABASE_URL")
    dsn = options.get("dsn") or os.environ.get(dsn_env)
    if not dsn:
        if dsn_env != "DATABASE_URL":  # a named variable that is missing is a mistake
            raise ValueError(f"the environment variable {dsn_env} is not set")
        dsn = DEFAULT_DSN
    if options.get("database"):
        parts = urlsplit(dsn)
        dsn = urlunsplit(parts._replace(path="/" + options["database"]))
    return dsn


def database_name(dsn: str) -> str:
    return urlsplit(dsn).path.lstrip("/")


def check_may_reset(dsn: str) -> None:
    """`reset: true` empties a database. Only a test database may be emptied this way.

    The demo database is emptied by `make seed`, which says so explicitly.
    """
    name = database_name(dsn)
    if "test" not in name:
        raise ValueError(
            f"reset is only allowed on a test database, and '{name}' is not one "
            "(its name must contain 'test')"
        )
