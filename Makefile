# Atajos para Linux/macOS (en Windows usa scripts\*.bat o las tareas de VS Code)
.PHONY: setup run test lint format docker

setup:
	./scripts/setup.sh

run:
	.venv/bin/python -m app

test:
	.venv/bin/python -m pytest -v

lint:
	.venv/bin/python -m ruff check app tests

format:
	.venv/bin/python -m ruff format app tests

docker:
	docker compose up --build
