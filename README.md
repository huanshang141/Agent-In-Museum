# MuseAI Backend

[简体中文](README.zh-CN.md)

MuseAI is an AI-powered museum guide backend service built with FastAPI.
It provides JWT-authenticated multi-user sessions and a RAG-based Q&A flow
for exhibit navigation.

## Retrieval Pipeline (Phase 2)

- Three-level hierarchical sliding-window chunking (`L1/L2/L3`)
  - Default windows/overlaps: `1200/240`, `420/100`, `160/40`
- Tiered storage strategy
  - `L1/L2` persisted in PostgreSQL `documents` with parent-child links
  - `L3` embedded and indexed in Milvus, mapped back to owning `L2`
- Hybrid retrieval for Q&A
  - Dense retrieval from Milvus + sparse retrieval from PostgreSQL FTS (BM25-style ranking)
  - RRF fusion followed by pluggable rerank (`Noop` and `Heuristic` implementations)

### Default Retrieval Tuning

- `RAG_DENSE_TOP_K=24`
- `RAG_SPARSE_TOP_K=24`
- `RAG_FUSION_TOP_K=30`
- `RAG_RERANK_TOP_N=12`

These values target a balanced relevance/latency profile and can be overridden via `.env`.

## Tech Stack

- FastAPI + SQLAlchemy (async)
- PostgreSQL + Redis + Milvus (Docker Compose)
- Provider factory for model access:
  - OpenAI-compatible LLM (`base_url`, `api_key`, `model`)
  - Embeddings via `openai` or `ollama` (default: `ollama`)

## Quick Start

1. Install dependencies:

```bash
uv sync --extra dev
```

2. Create local environment file:

```bash
cp .env.example .env
```

3. Start infrastructure:

```bash
docker-compose up -d
```

4. Initialize sample exhibits:

```bash
uv run python scripts/init_data.py
```

5. Run API server:

```bash
uv run uvicorn app.main:app --reload
```

Health check:

```bash
curl http://localhost:8000/health
```

## Provider Configuration

Core provider variables are documented in `.env.example`.

- LLM (OpenAI-compatible):
  - `LLM_PROVIDER=openai_compatible`
  - `LLM_BASE_URL`
  - `LLM_API_KEY`
  - `LLM_MODEL`
- Embeddings:
  - `EMBEDDING_PROVIDER=ollama` (default)
  - `EMBEDDING_PROVIDER=openai`

For local Ollama embeddings, ensure the Ollama service is running and the model
in `EMBEDDING_OLLAMA_MODEL` is available.

## Main API Routes

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/exhibits/`
- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/ask`

## Tests

The test suite is organized into three layers:

**Unit Tests:** Fast, isolated tests with no external dependencies. These use the `isolated_settings` fixture that ignores local `.env` files.

**Integration Tests:** Tests that require external services (database, Milvus, etc.). Disabled by default to ensure tests run reliably in any environment.

**Live API Tests:** Tests that require real API keys and make actual API calls. Disabled by default for security and cost reasons.

Run lint + tests:

```bash
# Lint and format check
uv run ruff check app tests scripts
uv run ruff format --check .

# Run unit tests only (default)
uv run pytest tests/ -v --cov=app --cov-report=term-missing

# Run integration tests (requires external services)
uv run pytest tests/integration/ --run-integration -v

# Run live API tests (requires real API keys)
SILICONFLOW_API_KEY=xxx uv run pytest tests/integration/ --run-live-api -v

# Run all tests
uv run pytest --run-integration --run-live-api
```

## Midterm Debt Remediation Verification

Run the one-command verification script to validate the midterm debt remediation:

```bash
bash scripts/verify_debt_remediation.sh
```

This runs:
- Ruff linting checks
- Python unit tests
- Frontend tests
- Frontend build

## Diagnostic Scripts

Diagnostic scripts are CLI tools for manual testing and debugging. They are located in `scripts/diagnostics/`.

```bash
# Check RAG pipeline integrity (dense, sparse, RRF fusion, rerank)
uv run python scripts/diagnostics/rag_pipeline_check.py

# Check SiliconFlow rerank API configuration and connectivity
uv run python scripts/diagnostics/siliconflow_rerank_check.py
```
