# Contributing

1. Clone the repository and install dev dependencies with `uv sync --extra dev` (or `pip install -e ".[dev]"`).
2. Run lint, format, type check, security scan, and tests before opening a PR:
   - `ruff check .`
   - `ruff format --check .`
   - `mypy src/yt_dlp_manifest`
   - `bandit -r src/yt_dlp_manifest -ll`
   - `pytest --cov`
3. Keep changes focused and paired with unit tests.
