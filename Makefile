.PHONY: install test run-backend run-frontend

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	cd frontend && npm install

test:
	cd backend && ../.venv/bin/python -m pytest tests -v

run-backend:
	cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000

run-frontend:
	cd frontend && npm run dev
