from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# 常用 Embedding 模型维度映射
EMBEDDING_DIMENSIONS = {
    # OpenAI 模型
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
    # Ollama 模型
    "nomic-embed-text": 768,
    "qwen3-embedding:8b": 4096,
    "qwen3-embedding:4b": 2048,
    "mxbai-embed-large": 1024,
    "snowflake-arctic-embed": 1024,
    "bge-m3": 1024,
    "bge-large": 1024,
}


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

    llm_provider: str = "openai_compatible"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    embedding_provider: str = "ollama"
    embedding_openai_base_url: str = "https://api.openai.com/v1"
    embedding_openai_api_key: str = ""
    embedding_openai_model: str = "text-embedding-3-small"
    embedding_ollama_base_url: str = "http://localhost:11434"
    embedding_ollama_model: str = "nomic-embed-text"

    rag_l1_window: int = 1200
    rag_l1_overlap: int = 240
    rag_l2_window: int = 420
    rag_l2_overlap: int = 100
    rag_l3_window: int = 160
    rag_l3_overlap: int = 40
    rag_dense_top_k: int = 24
    rag_sparse_top_k: int = 24
    rag_fusion_top_k: int = 30
    rag_rerank_top_n: int = 12

    rerank_provider: str = "heuristic"
    rerank_return_documents: bool = True
    rerank_vllm_base_url: str = "http://localhost:8000"
    rerank_vllm_model: str = "Qwen/Qwen3-Reranker-8B"
    rerank_vllm_timeout: float = 3.0
    rerank_vllm_endpoint: str = "/v1/rerank"
    rerank_siliconflow_base_url: str = "https://api.siliconflow.cn"
    rerank_siliconflow_api_key: str = ""
    rerank_siliconflow_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_siliconflow_timeout: float = 3.0

    rag_max_attempts: int = 2
    rag_llm_grade_weight: float = 0.7
    rag_rerank_grade_weight: float = 0.3
    rag_relevance_threshold: float = 0.5
    rag_multi_turn_timeout: int = 60

    @property
    def embedding_vector_dimension(self) -> int:
        """获取当前配置embedding模型的向量维度"""
        if self.embedding_provider == "openai":
            model = self.embedding_openai_model
        else:
            model = self.embedding_ollama_model

        # 如果模型不在映射表中，使用默认值1536（OpenAI标准）
        return EMBEDDING_DIMENSIONS.get(model, 1536)


@lru_cache
def get_settings() -> Settings:
    return Settings()
