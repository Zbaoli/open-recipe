"""数据模型 — MVP 单表设计，食材存 JSONB。"""

from pgvector.sqlalchemy import Vector
from sqlalchemy import Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from open_recipe.config import settings


class Base(DeclarativeBase):
    pass


class Recipe(Base):
    """食谱表 — 核心数据模型。

    食材以 JSONB 数组存储原始文本（如 ["1 cup flour", "2 eggs"]），
    跳过 NLP 解析，MVP 阶段通过 FTS + 向量搜索实现食材检索。
    """

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    ingredients: Mapped[dict] = mapped_column(JSONB, nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text)
    cuisine: Mapped[str | None] = mapped_column(Text)
    prep_time: Mapped[int | None] = mapped_column()
    source_url: Mapped[str | None] = mapped_column(Text)
    ner: Mapped[dict | None] = mapped_column(JSONB, nullable=True, comment="食材名列表，如 [\"flour\", \"eggs\"]")
    embedding = mapped_column(Vector(settings.embedding_dimension), nullable=True)

    __table_args__ = (
        # 全文搜索索引
        Index(
            "idx_recipes_fts",
            text("to_tsvector('english', title || ' ' || ingredients::text)"),
            postgresql_using="gin",
        ),
        # HNSW 向量搜索索引（预防全量数据性能问题）
        Index(
            "idx_recipes_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    def __repr__(self) -> str:
        return f"<Recipe(id={self.id}, title='{self.title[:30]}...')>"
