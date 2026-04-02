import pytest
from sqlalchemy import text

import app.api.v1.chat as chat_api
import app.api.v1.debug as debug_api


@pytest.mark.asyncio
async def test_ask_debug_returns_trace_payload(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "rag_debug_user",
            "email": "rag_debug_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "rag_debug_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "RAG Lab Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    async def fake_retrieve_context_with_trace(
        db,
        query,
        exhibit_id=None,
        top_k=5,
        rerank_provider=None,
        rerank_model=None,
        rerank_top_n=None,
        rerank_timeout_ms=None,
    ):
        del db, exhibit_id, top_k, rerank_provider, rerank_model, rerank_top_n, rerank_timeout_ms
        return ["mock context"], {
            "dense": [{"document_id": "dense-1", "rank": 1, "score": 0.91}],
            "sparse": [{"document_id": "sparse-1", "rank": 1, "score": 0.75}],
            "rrf": [{"document_id": "rrf-1", "rank": 1, "score": 0.88}],
            "rerank": [{"document_id": "rerank-1", "rank": 1, "score": 0.95}],
            "final_context": [{"document_id": "final-1", "rank": 1, "content": query}],
        }

    async def fake_generate_answer(query, contexts):
        del contexts
        return f"answer:{query}"

    monkeypatch.setattr(debug_api, "retrieve_context_with_trace", fake_retrieve_context_with_trace)
    monkeypatch.setattr(debug_api, "generate_answer", fake_generate_answer)

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={"session_id": session_id, "message": "四羊方尊有什么历史价值？"},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["session_id"] == session_id
    assert payload["answer"] == "answer:四羊方尊有什么历史价值？"
    assert isinstance(payload["latency_ms"], int)
    assert payload["latency_ms"] >= 0
    assert set(payload["trace"].keys()) == {"dense", "sparse", "rrf", "rerank", "final_context"}
    assert payload["trace"]["dense"][0]["document_id"] == "dense-1"
    assert payload["trace"]["final_context"][0]["document_id"] == "final-1"


@pytest.mark.asyncio
async def test_ask_debug_passes_rerank_provider(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "rerank_provider_user",
            "email": "rerank_provider_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "rerank_provider_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Rerank Provider Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    captured = {"rerank_provider": None}

    async def fake_retrieve_context_with_trace(
        db,
        query,
        exhibit_id=None,
        top_k=5,
        rerank_provider=None,
        rerank_model=None,
        rerank_top_n=None,
        rerank_timeout_ms=None,
    ):
        del db, query, exhibit_id, top_k, rerank_model, rerank_top_n, rerank_timeout_ms
        captured["rerank_provider"] = rerank_provider
        return ["mock context"], {"dense": [], "sparse": [], "rrf": [], "rerank": [], "final_context": []}

    async def fake_generate_answer(query, contexts):
        del query, contexts
        return "ok"

    monkeypatch.setattr(debug_api, "retrieve_context_with_trace", fake_retrieve_context_with_trace)
    monkeypatch.setattr(debug_api, "generate_answer", fake_generate_answer)

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={"session_id": session_id, "message": "问答", "rerank_provider": "vllm"},
        headers=headers,
    )

    assert response.status_code == 200
    assert captured["rerank_provider"] == "vllm"


@pytest.mark.asyncio
async def test_ask_passes_rerank_provider(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "rerank_provider_ask_user",
            "email": "rerank_provider_ask_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "rerank_provider_ask_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Rerank Provider Ask Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    captured = {"rerank_provider": None}

    async def fake_retrieve_context(
        db,
        query,
        exhibit_id=None,
        top_k=5,
        rerank_provider=None,
        rerank_model=None,
        rerank_top_n=None,
        rerank_timeout_ms=None,
    ):
        del db, query, exhibit_id, top_k, rerank_model, rerank_top_n, rerank_timeout_ms
        captured["rerank_provider"] = rerank_provider
        return ["mock context"]

    async def fake_generate_answer(query, contexts):
        del query, contexts
        return "ok"

    monkeypatch.setattr(chat_api, "retrieve_context", fake_retrieve_context)
    monkeypatch.setattr(chat_api, "generate_answer", fake_generate_answer)

    response = await client.post(
        "/api/v1/chat/ask",
        json={"session_id": session_id, "message": "问答", "rerank_provider": "vllm"},
        headers=headers,
    )

    assert response.status_code == 200
    assert captured["rerank_provider"] == "vllm"


@pytest.mark.asyncio
async def test_ask_debug_invalid_rerank_provider_returns_422(client):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "invalid_rerank_user",
            "email": "invalid_rerank_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "invalid_rerank_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Invalid Rerank Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={"session_id": session_id, "message": "问答", "rerank_provider": "invalid-provider"},
        headers=headers,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_ask_debug_rolls_back_open_transaction_when_answer_generation_fails(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "rollback_user",
            "email": "rollback_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "rollback_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Rollback Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    async def fake_retrieve_context_with_trace(
        db,
        query,
        exhibit_id=None,
        top_k=5,
        rerank_provider=None,
        rerank_model=None,
        rerank_top_n=None,
        rerank_timeout_ms=None,
    ):
        del db, query, exhibit_id, top_k, rerank_provider, rerank_model, rerank_top_n, rerank_timeout_ms
        return ["mock context"], {"dense": [], "sparse": [], "rrf": [], "rerank": [], "final_context": []}

    async def failing_generate_answer(query, contexts):
        del query, contexts
        raise RuntimeError("simulated llm failure")

    monkeypatch.setattr(debug_api, "retrieve_context_with_trace", fake_retrieve_context_with_trace)
    monkeypatch.setattr(debug_api, "generate_answer", failing_generate_answer)

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={"session_id": session_id, "message": "请介绍四羊方尊"},
        headers=headers,
    )

    assert response.status_code == 502


@pytest.mark.asyncio
async def test_ask_debug_recovers_when_sparse_retrieval_errors(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "sparse_failure_user",
            "email": "sparse_failure_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "sparse_failure_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Sparse Failure Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    async def fake_dense_retrieve(query, exhibit_id, top_k):
        del query, exhibit_id, top_k
        return []

    async def failing_sparse_retrieve(db, query, exhibit_id, top_k):
        del query, exhibit_id, top_k
        await db.execute(text("SELECT * FROM definitely_missing_table"))
        return []

    async def fake_generate_answer(query, contexts):
        del query, contexts
        return "fallback answer"

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", failing_sparse_retrieve)
    monkeypatch.setattr(debug_api, "generate_answer", fake_generate_answer)

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={"session_id": session_id, "message": "请介绍四羊方尊"},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "fallback answer"


@pytest.mark.asyncio
async def test_ask_debug_passes_advanced_rerank_fields(client, monkeypatch):
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "advanced_rerank_user",
            "email": "advanced_rerank_user@example.com",
            "password": "secret123",
        },
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"username": "advanced_rerank_user", "password": "secret123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    session_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "Advanced Rerank Session"},
        headers=headers,
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    captured = {}

    async def fake_retrieve_context_with_trace(
        db,
        query,
        exhibit_id=None,
        top_k=5,
        rerank_provider=None,
        rerank_model=None,
        rerank_top_n=None,
        rerank_timeout_ms=None,
    ):
        del db, query, exhibit_id, top_k
        captured.update(
            rerank_provider=rerank_provider,
            rerank_model=rerank_model,
            rerank_top_n=rerank_top_n,
            rerank_timeout_ms=rerank_timeout_ms,
        )
        return ["ctx"], {"dense": [], "sparse": [], "rrf": [], "rerank": [], "final_context": []}

    async def fake_generate_answer(query, contexts):
        del query, contexts
        return "ok"

    monkeypatch.setattr(debug_api, "retrieve_context_with_trace", fake_retrieve_context_with_trace)
    monkeypatch.setattr(debug_api, "generate_answer", fake_generate_answer)

    response = await client.post(
        "/api/v1/debug/ask-debug",
        json={
            "session_id": session_id,
            "message": "问答",
            "rerank_provider": "vllm",
            "rerank_model": "custom-model",
            "rerank_top_n": 10,
            "rerank_timeout_ms": 5000,
        },
        headers=headers,
    )

    assert response.status_code == 200
    assert captured["rerank_provider"] == "vllm"
    assert captured["rerank_model"] == "custom-model"
    assert captured["rerank_top_n"] == 10
    assert captured["rerank_timeout_ms"] == 5000
