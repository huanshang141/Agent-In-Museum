"""Debug API schemas."""

from pydantic import BaseModel, Field


class TokenizeRequest(BaseModel):
    """Tokenization request schema."""

    text: str = Field(..., description="需要分词的文本")
    mode: str = Field(..., description="分词模式: precise (精确模式) 或 full (全模式)", pattern="^(precise|full)$")


class TokenizeResponse(BaseModel):
    """Tokenization response schema."""

    tokens: list[str] = Field(..., description="分词结果列表")
    token_count: int = Field(..., description="分词数量")
    mode: str = Field(..., description="使用的分词模式")
