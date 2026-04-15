"""数据库连接和会话管理。"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from open_recipe.config import settings

engine = create_engine(settings.database_url, echo=False)
SessionLocal = sessionmaker(engine)


def get_session() -> Session:
    """获取数据库会话。"""
    return SessionLocal()


def init_db() -> None:
    """初始化数据库表结构。"""
    from open_recipe.models import Base

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
