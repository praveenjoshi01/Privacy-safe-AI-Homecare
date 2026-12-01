.PHONY: setup dev demo backend-demo backend frontend test check seed db-start db-stop db-create db-status

PG_BIN := /opt/homebrew/opt/postgresql@17/bin

# Postgres 17, installed with Homebrew. It also starts at login.
db-start:
	brew services start postgresql@17

db-stop:
	brew services stop postgresql@17

db-status:
	$(PG_BIN)/pg_isready

# Create the two databases. Safe to run again.
db-create:
	-$(PG_BIN)/createdb homecare
	-$(PG_BIN)/createdb homecare_test

# Install everything once.
setup:
	cd backend && uv sync --all-groups
	cd frontend && pnpm install

# Start backend and frontend together. Ctrl-C stops both.
dev:
	./scripts/dev.sh

# The same, on the real parts: Postgres, fixtures, Whisper, local models.
# Run `make db-start` and `make seed` first.
demo:
	APP_CONFIG=config.demo.yaml ./scripts/dev.sh

backend-demo:
	cd backend && APP_CONFIG=config.demo.yaml uv run uvicorn app.api.main:app --host 127.0.0.1 --port 8000

backend:
	cd backend && uv run uvicorn app.api.main:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd frontend && pnpm dev

# Backend tests.
test:
	cd backend && uv run pytest -q

# Empty the Postgres store and load the synthetic demo data.
seed:
	cd backend && uv run python -m app.adapters.records.seed

# Everything a merge has to pass.
check: test
	cd frontend && pnpm test
	cd frontend && pnpm build
