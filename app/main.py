import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.services.bm25_init import init_bm25_tables
from app.services.milvus import create_collection_if_not_exists
from app.services.sparse_retrieval import ensure_sparse_index

DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:3000"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await init_bm25_tables()
    except Exception as exc:
        raise RuntimeError("BM25 tables initialization failed during startup") from exc

    try:
        await ensure_sparse_index()
    except Exception as exc:
        raise RuntimeError("Sparse retrieval bootstrap failed during startup") from exc

    try:
        await asyncio.to_thread(create_collection_if_not_exists)
    except Exception as exc:
        raise RuntimeError("Milvus bootstrap failed during startup") from exc

    yield


app = FastAPI(
    title="MuseAI - Museum AI Guide System",
    description="AI-powered museum digital curation and guide system",
    version="0.1.0",
    lifespan=lifespan,
)

cors_allow_origins = [
    origin.strip() for origin in os.getenv("CORS_ALLOW_ORIGINS", DEFAULT_CORS_ORIGINS).split(",") if origin.strip()
]

if "*" in cors_allow_origins:
    raise RuntimeError("Invalid CORS configuration: CORS_ALLOW_ORIGINS cannot include '*' when allow_credentials=True")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
