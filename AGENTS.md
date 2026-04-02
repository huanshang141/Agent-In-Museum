# MuseAI - Agentic Coding Instructions

Welcome to the MuseAI project (Museum AI Digital Curation and Guide System). This document provides architectural context, commands, and code style rules to ensure consistency.

**CRITICAL RULE FOR AGENTS**: The Python portion of this project is strictly managed using **`uv`**. You must always use `uv` for package management, running scripts, and managing virtual environments. Do not use `pip` directly.

---

## 1. Project Structure & Tech Stack

*   **Backend (`/app`)**: Python 3.12+, FastAPI, Pydantic, SQLAlchemy, Langchain, Milvus, Redis, PostgreSQL.
*   **Frontend (`/frontend`)**: Vue 3, Vite, Element Plus, Axios.
*   **Tests (`/tests`)**: Pytest.
*   **Scripts (`/scripts`)**: Utility scripts including `verify_debt_remediation.sh` for one-command verification.
*   **Diagnostics (`/scripts/diagnostics`)**: CLI diagnostic scripts for manual testing and debugging.

---

## 2. Essential Commands (Using `uv`)

Always prefix python module executions with `uv run` to ensure you are operating within the isolated project environment.

### Dependency Management
*   **Sync Environment**: `uv sync --all-extras`
*   **Add Dependency**: `uv add <package>` (or `uv add --dev <package>`)
*   **Remove Dependency**: `uv remove <package>`

### Application Execution
*   **Start Local Dev Server**: 
    ```bash
    uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
    ```

### 3. Build, Lint & Test Commands

#### Linting and Formatting (Ruff)
Ruff is the primary linter and formatter.
*   **Check code**: `uv run ruff check .`
*   **Auto-fix issues**: `uv run ruff check --fix .`
*   **Format code**: `uv run ruff format .`

#### Type Checking (MyPy)
*   **Run type checker**: `uv run mypy app/`

#### Testing (Pytest)
Testing is heavily reliant on `pytest` and `pytest-asyncio`.

**Test Layers:**
- **Unit Tests** (`tests/*.py`): Fast, isolated tests using `isolated_settings` fixture. No external dependencies.
- **Integration Tests** (`tests/integration/*.py`): Tests requiring external services. Disabled by default.
- **Live API Tests**: Tests requiring real API keys. Disabled by default.

**Running Tests:**
```bash
# Run all unit tests (default, fully isolated)
uv run pytest tests/ -v

# Run integration tests (requires external services)
uv run pytest tests/integration/ --run-integration -v

# Run live API tests (requires real API keys)
SILICONFLOW_API_KEY=xxx uv run pytest tests/integration/ --run-live-api -v

# Run all tests including integration
uv run pytest --run-integration --run-live-api

# Run a specific test file
uv run pytest tests/api/test_artifacts.py

# Run a single specific test function
uv run pytest tests/api/test_artifacts.py::test_create_artifact

# Run tests with coverage
uv run pytest --cov=app tests/
```

**Test Configuration:**
- Unit tests automatically use `isolated_settings` fixture that ignores local `.env` files
- Integration tests use `integration_settings` fixture that reads from environment variables only
- API tests use `require_api_key` fixture that skips if keys are missing

---

## 4. Code Style & Guidelines

### Python Backend
*   **Formatting**: We use Ruff with a configured maximum line length of **120 characters**. Target Python version is 3.12.
*   **Imports**: Rely on Ruff's import sorting (`I` rule). Standardize to `import module` and `from module import X`. Avoid wildcard imports.
*   **Type Hinting**: **Mandatory**. Use native Python 3.12 syntax (e.g., `dict[str, int]`, `str | None` instead of `Optional[str]`). All function signatures must be fully typed.
*   **Naming Conventions**:
    *   Classes and Exceptions: `PascalCase`
    *   Functions, Methods, Variables, Modules: `snake_case`
    *   Constants: `UPPER_SNAKE_CASE`
*   **Error Handling**: 
    *   Use explicit `try/except` blocks for external calls (database, external APIs, LLMs).
    *   Raise specific FastAPI `HTTPException`s at the routing layer for invalid client input. 
    *   Do not silently swallow exceptions. Always log them appropriately using the standardized logger.
*   **Asynchronous Programming**: Default to `async def` for any I/O bound operations (DB queries via `asyncpg`, API calls via `httpx`).

### Database & ORM (SQLAlchemy)
*   Use SQLAlchemy 2.0 style async operations (e.g., `AsyncSession`, `select()`, `execute()`).
*   Database migrations are managed by Alembic. Any changes to SQLAlchemy models in `app/models/` must be followed by generating an alembic migration.

#### BM25 Statistical Models
The BM25 sparse retrieval system uses three interrelated tables:

*   **`bm25_vocab`**: Vocabulary table storing document frequency (DF) for each term.
    *   `term`: Unique term string (indexed)
    *   `doc_freq`: Number of documents containing this term
*   **`bm25_doc_stats`**: Per-document statistics.
    *   `document_id`: Foreign key to documents table
    *   `term_count`: Total number of tokens in the document
*   **`bm25_term_freq`**: Per-document term frequencies for idempotent updates.
    *   `document_id`: Foreign key to documents table
    *   `term`: The term string
    *   `freq`: Frequency of this term in the document

**Important**: When updating document statistics, the system tracks which terms belong to which document to ensure idempotent operations. Deleting a document correctly decrements `doc_freq` for all its terms.

### LLM & RAG Integration (Langchain)
*   Encapsulate Langchain operations to prevent bleeding into the routing layer.
*   Vector search uses Milvus (`pymilvus`). Ensure that queries are batched when appropriate for efficiency.

### Frontend
*   To interact with the frontend:
    ```bash
    cd frontend
    npm install
    npm run dev
    ```
*   Keep logic encapsulated within Vue Composition API (`<script setup>`).

---
*Note: Follow these instructions closely when acting autonomously in this repository.*
