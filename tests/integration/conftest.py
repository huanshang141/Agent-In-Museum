import pytest

from app.config import Settings


@pytest.fixture(scope="session")
def integration_settings():
    """集成测试配置，从环境变量读取，不读取 .env"""
    return Settings(_env_file=None)


@pytest.fixture(scope="session")
def require_api_key(integration_settings):
    """确保API密钥存在，否则跳过"""
    key = integration_settings.rerank_siliconflow_api_key
    if not key:
        pytest.skip("需要 SILICONFLOW_API_KEY 环境变量")
    return key
