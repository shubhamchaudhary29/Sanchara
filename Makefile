.PHONY: db install test lint format run migrate seed import sweep web web-test

db:
	docker compose up -d --wait db

install:
	cd backend && python -m pip install -e ".[dev]"

test:
	cd backend && python -m pytest

lint:
	cd backend && ruff check . && ruff format --check .

format:
	cd backend && ruff check --fix . && ruff format .

migrate:
	cd backend && alembic upgrade head

run:
	cd backend && uvicorn app.main:app --reload

seed:
	cd backend && python -m app.seed_demo

# Expire unpaid holds (run it every minute or so when payments are on)
sweep:
	cd backend && python -m app.payments.sweep

# make import SOURCE=bus_sample
import:
	cd backend && python -m app.imports $(SOURCE)

web:
	cd frontend && npm install && npm run dev

web-test:
	cd frontend && npm run lint && npm run build && npm test
