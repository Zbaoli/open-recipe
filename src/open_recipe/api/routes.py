"""FastAPI 路由 — /chat (SSE streaming), /search。"""

import json

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from loguru import logger
from pydantic import BaseModel

from open_recipe.agent.graph import chat_stream
from open_recipe.tools.search_recipes import search_recipes

router = APIRouter()


class ChatRequest(BaseModel):
    """对话请求体。"""

    message: str
    history: list[dict[str, str]] = []


@router.post("/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """对话接口 — SSE 流式返回 Agent 回复。"""
    logger.info(f"收到对话请求: '{request.message[:50]}...'")

    async def event_stream():
        async for token in chat_stream(request.message, request.history):
            yield f"data: {json.dumps({'token': token}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/search")
def search(
    q: str = Query(..., description="搜索查询"),
    mode: str = Query("hybrid", description="搜索模式: fulltext/semantic/hybrid"),
    limit: int = Query(10, ge=1, le=50),
):
    """直接搜索接口 — 返回食谱列表（非对话模式）。"""
    result_json = search_recipes.invoke({"query": q, "mode": mode, "limit": limit})
    return {"results": json.loads(result_json)}
