# MuseAI Backend

[简体中文](README.zh-CN.md)

MuseAI is an AI-powered museum guide backend service built with FastAPI.
It provides JWT-authenticated multi-user sessions and a RAG-based Q&A flow
for exhibit navigation.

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

Run lint + tests:

```bash
uv run ruff check app tests scripts
uv run pytest tests/ -v --cov=app --cov-report=term-missing
```
