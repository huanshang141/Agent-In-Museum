import pytest


@pytest.mark.asyncio
async def test_health_check_returns_healthy(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
