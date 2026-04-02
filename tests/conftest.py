import os
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.main as main_module
import app.models  # noqa: F401
import app.models.bm25  # noqa: F401
from app.core import deps
from app.database import Base
from app.models.bm25 import BM25TermFreq  # noqa: F401


def pytest_addoption(parser):
    parser.addoption("--run-integration", action="store_true", help="运行集成测试")
    parser.addoption("--run-live-api", action="store_true", help="运行真实API测试")


def pytest_configure(config):
    """注册集成测试标记"""
    config.addinivalue_line("markers", "integration: 需要外部服务的集成测试")
    config.addinivalue_line("markers", "live_api: 需要真实API密钥的测试")


def pytest_collection_modifyitems(config, items):
    """默认跳过集成测试，需显式启用"""
    skip_integration = pytest.mark.skip(reason="集成测试需显式启用: --run-integration")
    skip_live_api = pytest.mark.skip(reason="真实API测试需显式启用: --run-live-api")

    for item in items:
        if "integration" in item.keywords and not config.getoption("--run-integration"):
            item.add_marker(skip_integration)
        if "live_api" in item.keywords and not config.getoption("--run-live-api"):
            item.add_marker(skip_live_api)


TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture
def isolated_settings():
    """完全隔离的单元测试配置，不读取任何 .env 文件"""
    from app.config import Settings

    saved_env = {}
    env_keys = [
        "RERANK_SILICONFLOW_API_KEY",
        "LLM_API_KEY",
        "OPENAI_API_KEY",
        "EMBEDDING_OPENAI_API_KEY",
    ]

    for key in env_keys:
        if key in os.environ:
            saved_env[key] = os.environ[key]
            del os.environ[key]

    try:
        yield Settings(_env_file=None)
    finally:
        for key, value in saved_env.items():
            os.environ[key] = value


@pytest.fixture(autouse=True)
def patch_settings_for_unit_tests(monkeypatch):
    """自动为所有单元测试应用隔离配置"""
    from app.config import Settings

    env_keys = [
        "RERANK_SILICONFLOW_API_KEY",
        "LLM_API_KEY",
        "OPENAI_API_KEY",
        "EMBEDDING_OPENAI_API_KEY",
    ]

    saved_env = {}
    for key in env_keys:
        if key in os.environ:
            saved_env[key] = os.environ[key]
            monkeypatch.delenv(key, raising=False)

    original_init = Settings.__init__

    def isolated_init(self, *args, **kwargs):
        kwargs["_env_file"] = None
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(Settings, "__init__", isolated_init)

    yield

    for key, value in saved_env.items():
        os.environ[key] = value


@pytest_asyncio.fixture(autouse=True)
async def reset_database() -> AsyncGenerator[None, None]:
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        async with TestingSessionLocal() as session:
            yield session

    async def _noop_ensure_sparse_index() -> None:
        return None

    original_create_collection = main_module.create_collection_if_not_exists
    original_ensure_sparse_index = main_module.ensure_sparse_index
    original_overrides = dict(main_module.app.dependency_overrides)

    main_module.create_collection_if_not_exists = lambda: None
    main_module.ensure_sparse_index = _noop_ensure_sparse_index
    main_module.app.dependency_overrides[deps.get_db] = override_get_db

    transport = ASGITransport(app=main_module.app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client

    main_module.create_collection_if_not_exists = original_create_collection
    main_module.ensure_sparse_index = original_ensure_sparse_index
    main_module.app.dependency_overrides.clear()
    main_module.app.dependency_overrides.update(original_overrides)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator:
    async with TestingSessionLocal() as session:
        yield session
