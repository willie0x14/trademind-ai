.PHONY: install dev up down logs migrate revision test lint format typecheck check seed seed-new-user

install:
	python -m pip install -e ".[dev]"

dev:
	uvicorn trademind.main:app --reload --host 0.0.0.0 --port 8000

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api db

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(m)"

test:
	pytest

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy src

check: lint test

seed:
	python scripts/seed_demo.py

seed-new-user:
	python scripts/seed_new_user.py
