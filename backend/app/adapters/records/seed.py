"""Load a data set into the Postgres record store.

    cd backend && uv run python -m app.adapters.records.seed [--seed FOLDER] [--dsn-env NAME]

Empties the store first and loads FOLDER (default: data/synthetic), so running
it twice gives the same result. The connection string comes from the
environment variable DATABASE_URL (or the one named with --dsn-env), and
without it the local database `homecare` is used.
"""

from __future__ import annotations

import argparse
import logging

from app.adapters.records import postgres_fhir_r4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seed", default="data/synthetic")
    parser.add_argument("--dsn-env", default="DATABASE_URL")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    postgres_fhir_r4.build({"seed": args.seed, "dsn_env": args.dsn_env, "reset": True, "force_reset": True})
    print(f"Loaded {args.seed} into Postgres.")


if __name__ == "__main__":
    main()
