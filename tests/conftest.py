import sys
from collections.abc import AsyncGenerator
from pathlib import Path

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

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)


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
