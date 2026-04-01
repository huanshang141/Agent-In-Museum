import pytest


@pytest.mark.asyncio
async def test_tokenize_precise_mode(client):
    """Test tokenization with precise mode."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "自然语言处理", "mode": "precise"})

    assert response.status_code == 200
    data = response.json()
    assert "tokens" in data
    assert "token_count" in data
    assert data["mode"] == "precise"
    assert isinstance(data["tokens"], list)
    assert data["token_count"] == len(data["tokens"])
    # For precise mode, "自然语言处理" should be tokenized as ["自然语言", "处理"]
    assert "自然语言" in data["tokens"] or "处理" in data["tokens"]


@pytest.mark.asyncio
async def test_tokenize_full_mode(client):
    """Test tokenization with full mode."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "自然语言处理", "mode": "full"})

    assert response.status_code == 200
    data = response.json()
    assert "tokens" in data
    assert "token_count" in data
    assert data["mode"] == "full"
    assert isinstance(data["tokens"], list)
    assert data["token_count"] == len(data["tokens"])


@pytest.mark.asyncio
async def test_tokenize_mixed_text(client):
    """Test tokenization with mixed Chinese and English text."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "Python编程语言", "mode": "precise"})

    assert response.status_code == 200
    data = response.json()
    assert "tokens" in data
    assert data["token_count"] > 0


@pytest.mark.asyncio
async def test_tokenize_empty_text(client):
    """Test tokenization with empty text returns empty tokens."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "", "mode": "precise"})

    assert response.status_code == 200
    data = response.json()
    assert data["tokens"] == []
    assert data["token_count"] == 0


@pytest.mark.asyncio
async def test_tokenize_invalid_mode(client):
    """Test tokenization with invalid mode returns validation error."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "测试文本", "mode": "invalid_mode"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_tokenize_missing_text(client):
    """Test tokenization with missing text field returns validation error."""
    response = await client.post("/api/v1/debug/tokenize", json={"mode": "precise"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_tokenize_missing_mode(client):
    """Test tokenization with missing mode field returns validation error."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "测试文本"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_tokenize_whitespace_only(client):
    """Test tokenization with whitespace-only text returns empty tokens."""
    response = await client.post("/api/v1/debug/tokenize", json={"text": "   ", "mode": "precise"})

    assert response.status_code == 200
    data = response.json()
    assert data["tokens"] == []
    assert data["token_count"] == 0
