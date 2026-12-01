.PHONY: setup dev backend frontend test check

# Install everything once.
setup:
	cd backend && uv sync
	cd frontend && pnpm install

# Start backend and frontend together. Ctrl-C stops both.
dev:
	./scripts/dev.sh

backend:
	cd backend && uv run uvicorn app.api.main:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd frontend && pnpm dev

# Backend tests.
test:
	cd backend && uv run pytest -q

# Everything a merge has to pass.
check: test
	cd frontend && pnpm build
