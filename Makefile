.PHONY: install lint typecheck test security train api docker
install:
	python -m pip install -e ".[dev]"
lint:
	ruff check .
typecheck:
	mypy app
test:
	pytest --cov=sentinelgraph --cov-report=term --cov-report=xml
security:
	bandit -q -r app
	pip-audit
train:
	sentinelgraph train --input data/sample_transactions.csv --output artifacts/model.joblib
api:
	uvicorn sentinelgraph.api.main:app --host 127.0.0.1 --port 8000
docker:
	docker compose up --build
