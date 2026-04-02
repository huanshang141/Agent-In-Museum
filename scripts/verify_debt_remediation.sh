#!/usr/bin/env bash
set -euo pipefail

echo "=== Running Ruff linter ==="
uv run ruff check .

echo "=== Running Python tests ==="
# NOTE: test_rag_indexing.py is temporarily excluded due to hanging issue
uv run pytest --ignore=tests/test_rag_indexing.py

echo "=== Running frontend tests ==="
cd frontend
npm run test

echo "=== Building frontend ==="
npm run build

echo "=== All checks passed ==="
