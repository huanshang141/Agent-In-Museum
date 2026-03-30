# Phase 1: 基础设施与"数字百科"底座实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 搭建 FastAPI + PostgreSQL + Redis + Milvus 的 Docker-compose 基础设施，实现 JWT 鉴权与基础 RAG 导览功能。

**Architecture:** 采用分层架构 - API层(FastAPI) -> 服务层 -> 数据层(PG+Milvus+Redis)。JWT 用于用户认证，PG 存储用户数据和文档元数据，Milvus 存储向量，Redis 缓存热点数据。

**Tech Stack:** FastAPI, PostgreSQL, Redis, Milvus, Docker-compose, LangChain, OpenAI API, SQLAlchemy, Pydantic, PyJWT

---

## Task 1: 项目结构与依赖配置

**Files:**
- Create: `pyproject.toml` (modify)
- Create: `uv.lock` (generated)
- Create: `.env.example`
- Create: `.python-version`

**Step 1: 更新 pyproject.toml 添加所有依赖**

```toml
[project]
name = "agent-in-museum"
version = "0.1.0"
description = "MuseAI - Museum AI Digital Curation and Guide System"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.32.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.6.0",
    "sqlalchemy>=2.0.0",
    "asyncpg>=0.30.0",
    "alembic>=1.14.0",
    "redis>=5.2.0",
    "pymilvus>=2.5.0",
    "langchain>=0.3.0",
    "langchain-openai>=0.2.0",
    "langchain-community>=0.3.0",
    "langchain-milvus>=0.1.0",
    "python-jose[cryptography]>=3.3.0",
    "passlib[bcrypt]>=1.7.4",
    "python-multipart>=0.0.18",
    "httpx>=0.28.0",
    "pyyaml>=6.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "pytest-cov>=6.0.0",
    "ruff>=0.8.0",
    "mypy>=1.13.0",
]

[tool.ruff]
line-length = 120
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

**Step 2: 创建 .env.example**

```env
# Database
POSTGRES_USER=museai
POSTGRES_PASSWORD=museai_secret
POSTGRES_DB=museai
DATABASE_URL=postgresql+asyncpg://museai:museai_secret@localhost:5432/museai

# Redis
REDIS_URL=redis://localhost:6379/0

# Milvus
MILVUS_HOST=localhost
MILVUS_PORT=19530

# JWT
JWT_SECRET_KEY=your-super-secret-key-change-in-production
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=1440

# OpenAI
OPENAI_API_KEY=sk-your-openai-api-key
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini

# App
APP_ENV=development
DEBUG=true
```

**Step 3: 创建 .python-version**

```
3.12
```

**Step 4: 安装依赖**

Run: `uv sync`
Expected: 依赖安装成功，生成 uv.lock

**Step 5: Commit**

```bash
git add pyproject.toml .env.example .python-version
git commit -m "chore: add project dependencies and configuration"
```

---

## Task 2: Docker-compose 基础设施

**Files:**
- Create: `docker-compose.yml`
- Create: `docker/postgres/init.sql`
- Create: `docker/milvus/milvus.yaml`

**Step 1: 创建 docker-compose.yml**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    container_name: museai-postgres
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-museai}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-museai_secret}
      POSTGRES_DB: ${POSTGRES_DB:-museai}
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./docker/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-museai}"]
      interval: 5s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    container_name: museai-redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 5s
      retries: 5

  milvus-etcd:
    image: quay.io/coreos/etcd:v3.5.16
    container_name: museai-milvus-etcd
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
      - ETCD_SNAPSHOT_COUNT=50000
    volumes:
      - milvus_etcd_data:/etcd
    command: etcd -advertise-client-urls=http://127.0.0.1:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd
    healthcheck:
      test: ["CMD", "etcdctl", "endpoint", "health"]
      interval: 30s
      timeout: 20s
      retries: 3

  milvus-minio:
    image: minio/minio:RELEASE.2023-03-20T20-16-18Z
    container_name: museai-milvus-minio
    environment:
      MINIO_ACCESS_KEY: minioadmin
      MINIO_SECRET_KEY: minioadmin
    ports:
      - "9001:9001"
      - "9000:9000"
    volumes:
      - milvus_minio_data:/minio_data
    command: minio server /minio_data --console-address ":9001"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 30s
      timeout: 20s
      retries: 3

  milvus-standalone:
    image: milvusdb/milvus:v2.5.0
    container_name: museai-milvus
    command: ["milvus", "run", "standalone"]
    security_opt:
      - seccomp:unconfined
    environment:
      ETCD_ENDPOINTS: milvus-etcd:2379
      MINIO_ADDRESS: milvus-minio:9000
    volumes:
      - milvus_data:/var/lib/milvus
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"]
      interval: 30s
      start_period: 90s
      timeout: 20s
      retries: 3
    ports:
      - "19530:19530"
      - "9091:9091"
    depends_on:
      - milvus-etcd
      - milvus-minio

volumes:
  postgres_data:
  redis_data:
  milvus_etcd_data:
  milvus_minio_data:
  milvus_data:
```

**Step 2: 创建 docker/postgres/init.sql**

```sql
-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT true,
    is_superuser BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create exhibits table (展品)
CREATE TABLE IF NOT EXISTS exhibits (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    hall VARCHAR(100),
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create documents table (文档分块元数据)
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exhibit_id UUID REFERENCES exhibits(id) ON DELETE CASCADE,
    level INTEGER NOT NULL,
    parent_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    vector_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create chat_sessions table
CREATE TABLE IF NOT EXISTS chat_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    exhibit_id UUID REFERENCES exhibits(id) ON DELETE SET NULL,
    title VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create chat_messages table
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX idx_documents_exhibit_id ON documents(exhibit_id);
CREATE INDEX idx_documents_parent_id ON documents(parent_id);
CREATE INDEX idx_documents_level ON documents(level);
CREATE INDEX idx_chat_sessions_user_id ON chat_sessions(user_id);
CREATE INDEX idx_chat_messages_session_id ON chat_messages(session_id);
```

**Step 3: 启动 Docker 服务**

Run: `docker-compose up -d`
Expected: 所有服务启动成功

**Step 4: 验证服务状态**

Run: `docker-compose ps`
Expected: 所有服务状态为 healthy 或 running

**Step 5: Commit**

```bash
git add docker-compose.yml docker/
git commit -m "feat: add docker-compose infrastructure for pg, redis, milvus"
```

---

## Task 3: 项目目录结构

**Files:**
- Create: `app/__init__.py`
- Create: `app/main.py`
- Create: `app/config.py`
- Create: `app/database.py`
- Create: `app/models/__init__.py`
- Create: `app/models/user.py`
- Create: `app/models/exhibit.py`
- Create: `app/models/document.py`
- Create: `app/models/chat.py`
- Create: `app/schemas/__init__.py`
- Create: `app/schemas/user.py`
- Create: `app/schemas/exhibit.py`
- Create: `app/schemas/chat.py`
- Create: `app/api/__init__.py`
- Create: `app/api/v1/__init__.py`
- Create: `app/api/v1/router.py`
- Create: `app/api/v1/auth.py`
- Create: `app/api/v1/users.py`
- Create: `app/api/v1/exhibits.py`
- Create: `app/api/v1/chat.py`
- Create: `app/services/__init__.py`
- Create: `app/services/auth.py`
- Create: `app/services/embedding.py`
- Create: `app/services/rag.py`
- Create: `app/services/milvus.py`
- Create: `app/core/__init__.py`
- Create: `app/core/security.py`
- Create: `app/core/deps.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

**Step 1: 创建目录结构**

Run: `mkdir -p app/{models,schemas,api/v1,services,core} tests`

**Step 2: 创建 app/__init__.py**

```python
```

**Step 3: 创建 app/config.py**

```python
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://museai:museai_secret@localhost:5432/museai"
    redis_url: str = "redis://localhost:6379/0"
    milvus_host: str = "localhost"
    milvus_port: int = 19530

    jwt_secret_key: str = "your-super-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

**Step 4: 创建 app/database.py**

```python
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=settings.debug)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass
```

**Step 5: Commit**

```bash
git add app/ tests/
git commit -m "feat: add project directory structure and config"
```

---

## Task 4: 数据库模型定义

**Files:**
- Create: `app/models/user.py`
- Create: `app/models/exhibit.py`
- Create: `app/models/document.py`
- Create: `app/models/chat.py`
- Create: `app/models/__init__.py`

**Step 1: 创建 app/models/user.py**

```python
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

**Step 2: 创建 app/models/exhibit.py**

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Exhibit(Base):
    __tablename__ = "exhibits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    hall: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    documents: Mapped[list["Document"]] = relationship("Document", back_populates="exhibit", cascade="all, delete-orphan")
```

**Step 3: 创建 app/models/document.py**

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exhibit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("exhibits.id", ondelete="CASCADE"))
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    vector_id: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    exhibit: Mapped["Exhibit"] = relationship("Exhibit", back_populates="documents")
    parent: Mapped["Document | None"] = relationship("Document", remote_side=[id], back_populates="children")
    children: Mapped[list["Document"]] = relationship("Document", back_populates="parent", cascade="all, delete-orphan")
```

**Step 4: 创建 app/models/chat.py**

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exhibit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("exhibits.id", ondelete="SET NULL"))
    title: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User")
    exhibit: Mapped["Exhibit | None"] = relationship("Exhibit")
    messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")
```

**Step 5: 创建 app/models/__init__.py**

```python
from app.models.chat import ChatMessage, ChatSession
from app.models.document import Document
from app.models.exhibit import Exhibit
from app.models.user import User

__all__ = ["User", "Exhibit", "Document", "ChatSession", "ChatMessage"]
```

**Step 6: Commit**

```bash
git add app/models/
git commit -m "feat: add database models for user, exhibit, document, chat"
```

---

## Task 5: Pydantic Schemas

**Files:**
- Create: `app/schemas/user.py`
- Create: `app/schemas/exhibit.py`
- Create: `app/schemas/chat.py`
- Create: `app/schemas/__init__.py`

**Step 1: 创建 app/schemas/user.py**

```python
import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr


class UserBase(BaseModel):
    username: str
    email: EmailStr


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: uuid.UUID
    is_active: bool
    is_superuser: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str
    exp: datetime
```

**Step 2: 创建 app/schemas/exhibit.py**

```python
import uuid
from datetime import datetime

from pydantic import BaseModel


class ExhibitBase(BaseModel):
    name: str
    hall: str | None = None
    description: str | None = None


class ExhibitCreate(ExhibitBase):
    pass


class ExhibitResponse(ExhibitBase):
    id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
```

**Step 3: 创建 app/schemas/chat.py**

```python
import uuid
from datetime import datetime

from pydantic import BaseModel


class ChatMessageBase(BaseModel):
    content: str


class ChatMessageCreate(ChatMessageBase):
    pass


class ChatMessageResponse(ChatMessageBase):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionCreate(BaseModel):
    exhibit_id: uuid.UUID | None = None
    title: str | None = None


class ChatSessionResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    exhibit_id: uuid.UUID | None
    title: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    session_id: uuid.UUID
    message: str


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    answer: str
```

**Step 4: 创建 app/schemas/__init__.py**

```python
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse, ChatRequest, ChatResponse, ChatSessionCreate, ChatSessionResponse
from app.schemas.exhibit import ExhibitCreate, ExhibitResponse
from app.schemas.user import Token, TokenPayload, UserCreate, UserLogin, UserResponse

__all__ = [
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "Token",
    "TokenPayload",
    "ExhibitCreate",
    "ExhibitResponse",
    "ChatSessionCreate",
    "ChatSessionResponse",
    "ChatMessageCreate",
    "ChatMessageResponse",
    "ChatRequest",
    "ChatResponse",
]
```

**Step 5: Commit**

```bash
git add app/schemas/
git commit -m "feat: add pydantic schemas for user, exhibit, chat"
```

---

## Task 6: JWT 安全与认证核心

**Files:**
- Create: `app/core/security.py`
- Create: `app/core/deps.py`
- Create: `app/core/__init__.py`

**Step 1: 创建 app/core/security.py**

```python
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings

settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    to_encode = {"sub": str(subject), "exp": expire}
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError:
        return None
```

**Step 2: 创建 app/core/deps.py**

```python
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import async_session_maker
from app.models.user import User

security = HTTPBearer()


async def get_db() -> AsyncSession:
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    token = credentials.credentials
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    return user


DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
```

**Step 3: 创建 app/core/__init__.py**

```python
from app.core.deps import CurrentUser, DBSession, get_current_user, get_db
from app.core.security import create_access_token, decode_token, get_password_hash, verify_password

__all__ = [
    "get_db",
    "get_current_user",
    "DBSession",
    "CurrentUser",
    "verify_password",
    "get_password_hash",
    "create_access_token",
    "decode_token",
]
```

**Step 4: Commit**

```bash
git add app/core/
git commit -m "feat: add JWT security and auth dependencies"
```

---

## Task 7: 认证服务与API

**Files:**
- Create: `app/services/auth.py`
- Create: `app/api/v1/auth.py`
- Create: `app/services/__init__.py`

**Step 1: 创建 app/services/auth.py**

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import UserCreate


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, user_in: UserCreate) -> User:
    user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, username: str, password: str) -> User | None:
    user = await get_user_by_username(db, username)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user
```

**Step 2: 创建 app/api/v1/auth.py**

```python
from fastapi import APIRouter, HTTPException, status

from app.core.deps import DBSession
from app.core.security import create_access_token
from app.schemas.user import Token, UserCreate, UserLogin, UserResponse
from app.services.auth import authenticate_user, create_user, get_user_by_email, get_user_by_username

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate, db: DBSession):
    if await get_user_by_username(db, user_in.username):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already registered")
    if await get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = await create_user(db, user_in)
    return user


@router.post("/login", response_model=Token)
async def login(user_in: UserLogin, db: DBSession):
    user = await authenticate_user(db, user_in.username, user_in.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    access_token = create_access_token(str(user.id))
    return Token(access_token=access_token)
```

**Step 3: 创建 app/services/__init__.py**

```python
from app.services.auth import authenticate_user, create_user, get_user_by_email, get_user_by_username

__all__ = ["authenticate_user", "create_user", "get_user_by_email", "get_user_by_username"]
```

**Step 4: Commit**

```bash
git add app/services/auth.py app/services/__init__.py app/api/v1/auth.py
git commit -m "feat: add auth service and API endpoints"
```

---

## Task 8: Milvus 向量数据库服务

**Files:**
- Create: `app/services/milvus.py`

**Step 1: 创建 app/services/milvus.py**

```python
from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, MilvusClient

from app.config import get_settings

settings = get_settings()

COLLECTION_NAME = "museai_documents"
VECTOR_DIMENSION = 1536


def get_milvus_client() -> MilvusClient:
    return MilvusClient(uri=f"http://{settings.milvus_host}:{settings.milvus_port}")


def create_collection_if_not_exists() -> None:
    client = get_milvus_client()
    if client.has_collection(COLLECTION_NAME):
        return

    fields = [
        FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=255),
        FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="exhibit_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=VECTOR_DIMENSION),
    ]
    schema = CollectionSchema(fields=fields, description="Museum documents vector store")
    client.create_collection(collection_name=COLLECTION_NAME, schema=schema)

    collection = Collection(COLLECTION_NAME)
    index_params = {"metric_type": "COSINE", "index_type": "AUTOINDEX", "params": {}}
    collection.create_index(field_name="embedding", index_params=index_params)


async def insert_vectors(
    ids: list[str],
    document_ids: list[str],
    exhibit_ids: list[str],
    contents: list[str],
    embeddings: list[list[float]],
) -> None:
    client = get_milvus_client()
    data = [
        {"id": i, "document_id": did, "exhibit_id": eid, "content": c, "embedding": e}
        for i, did, eid, c, e in zip(ids, document_ids, exhibit_ids, contents, embeddings)
    ]
    client.insert(collection_name=COLLECTION_NAME, data=data)


async def search_vectors(query_embedding: list[float], top_k: int = 5, exhibit_id: str | None = None) -> list[dict]:
    client = get_milvus_client()
    filter_expr = f'exhibit_id == "{exhibit_id}"' if exhibit_id else None
    results = client.search(
        collection_name=COLLECTION_NAME,
        data=[query_embedding],
        limit=top_k,
        filter=filter_expr,
        output_fields=["document_id", "exhibit_id", "content"],
    )
    return results[0] if results else []
```

**Step 2: Commit**

```bash
git add app/services/milvus.py
git commit -m "feat: add milvus vector database service"
```

---

## Task 9: Embedding 服务

**Files:**
- Create: `app/services/embedding.py`

**Step 1: 创建 app/services/embedding.py**

```python
from langchain_openai import OpenAIEmbeddings

from app.config import get_settings

settings = get_settings()

_embeddings = None


def get_embeddings() -> OpenAIEmbeddings:
    global _embeddings
    if _embeddings is None:
        _embeddings = OpenAIEmbeddings(api_key=settings.openai_api_key, model=settings.openai_embedding_model)
    return _embeddings


async def embed_texts(texts: list[str]) -> list[list[float]]:
    embeddings = get_embeddings()
    return await embeddings.aembed_documents(texts)


async def embed_query(query: str) -> list[float]:
    embeddings = get_embeddings()
    return await embeddings.aembed_query(query)
```

**Step 2: Commit**

```bash
git add app/services/embedding.py
git commit -m "feat: add openai embedding service"
```

---

## Task 10: RAG 服务

**Files:**
- Create: `app/services/rag.py`

**Step 1: 创建 app/services/rag.py**

```python
import uuid

from langchain_openai import ChatOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document
from app.services.embedding import embed_query
from app.services.milvus import insert_vectors, search_vectors

settings = get_settings()

_llm = None


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(api_key=settings.openai_api_key, model=settings.openai_chat_model)
    return _llm


async def index_document(
    db: AsyncSession,
    exhibit_id: uuid.UUID,
    content: str,
    level: int = 3,
    parent_id: uuid.UUID | None = None,
) -> Document:
    doc = Document(exhibit_id=exhibit_id, level=level, parent_id=parent_id, content=content)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    from app.services.embedding import embed_texts

    embeddings = await embed_texts([content])
    vector_id = str(uuid.uuid4())

    await insert_vectors(
        ids=[vector_id],
        document_ids=[str(doc.id)],
        exhibit_ids=[str(exhibit_id)],
        contents=[content],
        embeddings=embeddings,
    )

    doc.vector_id = vector_id
    await db.commit()
    await db.refresh(doc)

    return doc


async def retrieve_context(db: AsyncSession, query: str, exhibit_id: uuid.UUID | None = None, top_k: int = 5) -> list[str]:
    query_embedding = await embed_query(query)
    results = await search_vectors(query_embedding, top_k=top_k, exhibit_id=str(exhibit_id) if exhibit_id else None)

    if not results:
        return []

    document_ids = [r["entity"]["document_id"] for r in results]
    result = await db.execute(select(Document).where(Document.id.in_(document_ids)))
    documents = result.scalars().all()
    doc_map = {str(d.id): d for d in documents}

    contexts = []
    for r in results:
        doc_id = r["entity"]["document_id"]
        if doc_id in doc_map:
            doc = doc_map[doc_id]
            contexts.append(doc.content)
            if doc.parent_id:
                parent_result = await db.execute(select(Document).where(Document.id == doc.parent_id))
                parent = parent_result.scalar_one_or_none()
                if parent and parent.content not in contexts:
                    contexts.append(parent.content)

    return contexts


async def generate_answer(query: str, contexts: list[str]) -> str:
    llm = get_llm()
    context_text = "\n\n".join(contexts)
    prompt = f"""你是一位专业的博物馆讲解员。请基于以下参考资料回答观众的问题。
如果参考资料中没有相关信息，请诚实告知。

参考资料：
{context_text}

观众问题：{query}

请用专业、友好、易懂的方式回答："""

    response = await llm.ainvoke(prompt)
    return response.content
```

**Step 2: Commit**

```bash
git add app/services/rag.py
git commit -m "feat: add RAG service with retrieval and generation"
```

---

## Task 11: 展品 API

**Files:**
- Create: `app/api/v1/exhibits.py`

**Step 1: 创建 app/api/v1/exhibits.py**

```python
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.exhibit import Exhibit
from app.schemas.exhibit import ExhibitCreate, ExhibitResponse

router = APIRouter(prefix="/exhibits", tags=["exhibits"])


@router.get("/", response_model=list[ExhibitResponse])
async def list_exhibits(db: DBSession, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Exhibit).offset(skip).limit(limit))
    return result.scalars().all()


@router.get("/{exhibit_id}", response_model=ExhibitResponse)
async def get_exhibit(exhibit_id: uuid.UUID, db: DBSession):
    result = await db.execute(select(Exhibit).where(Exhibit.id == exhibit_id))
    exhibit = result.scalar_one_or_none()
    if not exhibit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibit not found")
    return exhibit


@router.post("/", response_model=ExhibitResponse, status_code=status.HTTP_201_CREATED)
async def create_exhibit(exhibit_in: ExhibitCreate, db: DBSession, current_user: CurrentUser):
    exhibit = Exhibit(**exhibit_in.model_dump())
    db.add(exhibit)
    await db.commit()
    await db.refresh(exhibit)
    return exhibit
```

**Step 2: Commit**

```bash
git add app/api/v1/exhibits.py
git commit -m "feat: add exhibits API endpoints"
```

---

## Task 12: Chat API

**Files:**
- Create: `app/api/v1/chat.py`

**Step 1: 创建 app/api/v1/chat.py**

```python
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.schemas.chat import ChatMessageResponse, ChatRequest, ChatResponse, ChatSessionCreate, ChatSessionResponse
from app.services.rag import generate_answer, retrieve_context

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(session_in: ChatSessionCreate, db: DBSession, current_user: CurrentUser):
    session = ChatSession(user_id=current_user.id, exhibit_id=session_in.exhibit_id, title=session_in.title)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(db: DBSession, current_user: CurrentUser, skip: int = 0, limit: int = 20):
    result = await db.execute(
        select(ChatSession).where(ChatSession.user_id == current_user.id).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
async def get_messages(session_id: uuid.UUID, db: DBSession, current_user: CurrentUser):
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    result = await db.execute(select(ChatMessage).where(ChatMessage.session_id == session_id))
    return result.scalars().all()


@router.post("/ask", response_model=ChatResponse)
async def ask_question(request: ChatRequest, db: DBSession, current_user: CurrentUser):
    result = await db.execute(select(ChatSession).where(ChatSession.id == request.session_id))
    session = result.scalar_one_or_none()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    user_message = ChatMessage(session_id=request.session_id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    contexts = await retrieve_context(db, request.message, exhibit_id=session.exhibit_id)
    answer = await generate_answer(request.message, contexts)

    assistant_message = ChatMessage(session_id=request.session_id, role="assistant", content=answer)
    db.add(assistant_message)
    await db.commit()

    return ChatResponse(session_id=request.session_id, answer=answer)
```

**Step 2: Commit**

```bash
git add app/api/v1/chat.py
git commit -m "feat: add chat API with RAG integration"
```

---

## Task 13: API Router 与 Main App

**Files:**
- Create: `app/api/v1/router.py`
- Create: `app/api/v1/__init__.py`
- Create: `app/api/__init__.py`
- Create: `app/main.py`

**Step 1: 创建 app/api/v1/router.py**

```python
from fastapi import APIRouter

from app.api.v1 import auth, chat, exhibits

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(exhibits.router)
api_router.include_router(chat.router)
```

**Step 2: 创建 app/api/v1/__init__.py**

```python
from app.api.v1 import auth, chat, exhibits
from app.api.v1.router import api_router

__all__ = ["api_router", "auth", "exhibits", "chat"]
```

**Step 3: 创建 app/api/__init__.py**

```python
```

**Step 4: 创建 app/main.py**

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config import get_settings
from app.services.milvus import create_collection_if_not_exists

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_collection_if_not_exists()
    yield


app = FastAPI(
    title="MuseAI - Museum AI Guide System",
    description="AI-powered museum digital curation and guide system",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
```

**Step 5: Commit**

```bash
git add app/api/ app/main.py
git commit -m "feat: add FastAPI main app and router configuration"
```

---

## Task 14: 测试配置与基础测试

**Files:**
- Create: `tests/conftest.py`
- Create: `tests/test_health.py`
- Create: `tests/test_auth.py`

**Step 1: 创建 tests/conftest.py**

```python
import asyncio
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DATABASE_URL, echo=True)
async_session_maker_test = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker_test() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
```

**Step 2: 创建 tests/test_health.py**

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
```

**Step 3: 创建 tests/test_auth.py**

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={"username": "testuser", "email": "test@example.com", "password": "testpass123"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_register_duplicate_username(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"username": "testuser", "email": "test1@example.com", "password": "testpass123"},
    )
    response = await client.post(
        "/api/v1/auth/register",
        json={"username": "testuser", "email": "test2@example.com", "password": "testpass123"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_login_user(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"username": "loginuser", "email": "login@example.com", "password": "testpass123"},
    )
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "loginuser", "password": "testpass123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={"username": "wrongpass", "email": "wrong@example.com", "password": "correctpass"},
    )
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "wrongpass", "password": "wrongpass"},
    )
    assert response.status_code == 401
```

**Step 4: 运行测试**

Run: `uv run pytest tests/ -v`
Expected: 所有测试通过

**Step 5: Commit**

```bash
git add tests/
git commit -m "test: add test configuration and auth tests"
```

---

## Task 15: 示例数据与启动脚本

**Files:**
- Create: `scripts/init_data.py`
- Create: `scripts/run_dev.sh`

**Step 1: 创建 scripts/init_data.py**

```python
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_maker
from app.models.exhibit import Exhibit
from app.services.rag import index_document

SAMPLE_EXHIBITS = [
    {
        "name": "四羊方尊",
        "hall": "青铜器馆",
        "description": "四羊方尊是中国商代晚期的青铜礼器，1938年出土于湖南宁乡县黄材镇月山铺转耳仑的山腰上。现收藏于中国国家博物馆。四羊方尊是中国仍存商代青铜方尊中最大的一件，其边长为52.4厘米，高58.3厘米，重量34.5千克。四羊方尊集线雕、浮雕、圆雕于一器，把平面图像和立体雕塑结合起来，把器皿和动物形状结合起来，以异常高超的铸造工艺制成。",
    },
    {
        "name": "唐三彩骆驼载乐俑",
        "hall": "陶瓷馆",
        "description": "唐三彩骆驼载乐俑是唐代陶器的代表作，出土于陕西西安。骆驼昂首嘶鸣，驼背上驮着五位乐师和一位歌女，正在演奏各种乐器。这件作品生动展现了丝绸之路上的文化交融景象，乐师们的服饰和乐器融合了中原和西域的特色。",
    },
    {
        "name": "清明上河图",
        "hall": "书画馆",
        "description": "《清明上河图》是北宋画家张择端的传世名作，描绘了北宋都城汴京（今开封）清明时节的繁荣景象。画卷长528.7厘米，宽24.8厘米，以精致的笔法描绘了814个人物、83匹牲畜、29艘船只、30多栋房屋，是中国十大传世名画之一。",
    },
]


async def init_data():
    async with async_session_maker() as db:
        for exhibit_data in SAMPLE_EXHIBITS:
            result = await db.execute(select(Exhibit).where(Exhibit.name == exhibit_data["name"]))
            if result.scalar_one_or_none():
                continue

            exhibit = Exhibit(**exhibit_data)
            db.add(exhibit)
            await db.commit()
            await db.refresh(exhibit)

            await index_document(db, exhibit.id, exhibit_data["description"], level=2)
            print(f"Indexed exhibit: {exhibit.name}")


if __name__ == "__main__":
    asyncio.run(init_data())
```

**Step 2: 创建 scripts/run_dev.sh**

```bash
#!/bin/bash
set -e

echo "Starting development server..."
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Step 3: 给脚本添加执行权限**

Run: `chmod +x scripts/run_dev.sh`

**Step 4: Commit**

```bash
git add scripts/
git commit -m "feat: add sample data initialization script"
```

---

## Task 16: 最终验证

**Step 1: 启动所有服务**

Run: `docker-compose up -d`

**Step 2: 等待服务就绪**

Run: `sleep 30 && docker-compose ps`

**Step 3: 初始化数据库和示例数据**

Run: `cp .env.example .env && uv run python scripts/init_data.py`

**Step 4: 启动开发服务器**

Run: `uv run uvicorn app.main:app --reload`

**Step 5: 测试 API**

```bash
# 健康检查
curl http://localhost:8000/health

# 注册用户
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"visitor1","email":"visitor1@museum.com","password":"password123"}'

# 登录获取 token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"visitor1","password":"password123"}'

# 创建会话 (替换 YOUR_TOKEN)
curl -X POST http://localhost:8000/api/v1/chat/sessions \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"我的第一次导览"}'

# 提问 (替换 SESSION_ID 和 YOUR_TOKEN)
curl -X POST http://localhost:8000/api/v1/chat/ask \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"SESSION_ID","message":"四羊方尊是什么？"}'
```

**Step 6: 运行完整测试套件**

Run: `uv run pytest tests/ -v --cov=app --cov-report=term-missing`

**Step 7: 最终 Commit**

```bash
git add .
git commit -m "feat: complete phase 1 - infrastructure and basic RAG guide"
```

---

## 总结

Phase 1 完成后的系统能力：
1. Docker-compose 一键启动 FastAPI + PostgreSQL + Redis + Milvus
2. JWT 认证与多用户隔离
3. 基础 RAG 导览：用户可以就展品进行问答
4. 用户注册、登录、创建会话、提问的完整流程

下一步 (Phase 2) 将实现：
- 三级滑窗分块策略
- BM25 稀疏向量 + 稠密向量双路检索
- RRF 融合与 Rerank 重排
