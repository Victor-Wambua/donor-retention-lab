.PHONY: setup test lint format demo notebook clean

setup:
	uv sync

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .

demo:
	uv run donorlab generate
	uv run donorlab analyze
	uv run donorlab report
	@echo "open out/report.html"

notebook:
	uv run jupyter nbconvert --version >/dev/null 2>&1 || true
	uv run python notebooks/build_notebook.py

clean:
	rm -rf data out _site .pytest_cache .ruff_cache
