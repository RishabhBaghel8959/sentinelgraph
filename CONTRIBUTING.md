# Contributing

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/generate_synthetic_data.py
```

## Before opening a merge request

```bash
ruff check .
mypy app
pytest --cov=sentinelgraph --cov-report=term
bandit -q -r app
pip-audit
```

Keep changes small and testable. Add regression tests for data validation, time ordering, graph feature behavior, model artifacts, and API status codes. Do not commit secrets, raw customer data, local `.env` files, or trained model artifacts. Document data assumptions and security/privacy implications for any change that affects inputs, features, or model behavior.
