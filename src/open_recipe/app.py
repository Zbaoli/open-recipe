"""FastAPI 应用入口。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from open_recipe.api.routes import router
from open_recipe.config import settings
from open_recipe.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。"""
    logger.info("初始化数据库...")
    init_db()
    logger.info("应用启动完成")
    yield
    logger.info("应用关闭")


app = FastAPI(
    title="Open Recipe",
    description="个性化食谱推荐应用 — 智能对话式美食助手",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — 允许 Vue dev server 跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "open_recipe.app:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
    )
