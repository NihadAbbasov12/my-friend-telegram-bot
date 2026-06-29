.PHONY: install install-dev run test lint fmt docker-build docker-up docker-down clean

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

run:
	python -m app

test:
	pytest -q

lint:
	ruff check app tests

fmt:
	ruff format app tests

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache
