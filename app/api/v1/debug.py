"""Debug API routes."""

from fastapi import APIRouter, status

from app.schemas.debug import TokenizeRequest, TokenizeResponse
from app.services.bm25_tokenizer import tokenize

router = APIRouter(prefix="/debug", tags=["debug"])


@router.post("/tokenize", response_model=TokenizeResponse, status_code=status.HTTP_200_OK)
async def tokenize_text(request: TokenizeRequest) -> TokenizeResponse:
    """分词测试API.

    使用jieba分词器对文本进行分词，支持精确模式和全模式。

    - precise (精确模式): 试图将句子最精确地切开，适合文本分析
    - full (全模式): 把句子中所有可以成词的词语都扫描出来，速度快但可能有冗余
    """
    tokens = tokenize(request.text, mode=request.mode)

    return TokenizeResponse(
        tokens=tokens,
        token_count=len(tokens),
        mode=request.mode,
    )
