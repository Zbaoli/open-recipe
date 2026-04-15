"""增量 embedding 生成脚本 — 通过 Ollama bge-m3 生成。

只处理 embedding IS NULL 的记录。嵌入输入：title + ingredient names 拼接文本。

用法:
    uv run python scripts/generate_embeddings.py --batch-size 64
"""

import argparse

import httpx
from loguru import logger
from sqlalchemy import text

from open_recipe.config import settings
from open_recipe.db import engine


def embed_texts(client: httpx.Client, texts: list[str]) -> list[list[float]]:
    """调用 Ollama API 批量生成 embedding。"""
    resp = client.post(
        f"{settings.embedding_base_url}/api/embed",
        json={"model": settings.embedding_model, "input": texts},
        timeout=120.0,
    )
    resp.raise_for_status()
    return resp.json()["embeddings"]


def generate_embeddings(batch_size: int = 64) -> int:
    """为缺少 embedding 的食谱生成向量。"""
    with engine.begin() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM recipes WHERE embedding IS NULL"))
        pending_count = result.scalar()

    if pending_count == 0:
        logger.info("所有食谱已有 embedding，无需处理")
        return 0

    logger.info(f"待处理食谱数量: {pending_count}")
    logger.info(f"使用模型: {settings.embedding_model} @ {settings.embedding_base_url}")

    processed = 0

    with httpx.Client() as client:
        # 验证模型可用
        try:
            test_result = embed_texts(client, ["test"])
            dim = len(test_result[0])
            logger.info(f"模型验证通过，输出维度: {dim}")
        except Exception as e:
            logger.error(f"Ollama 连接失败: {e}")
            return 0

        while True:
            with engine.begin() as conn:
                result = conn.execute(
                    text("""
                        SELECT id, title, ingredients::text
                        FROM recipes
                        WHERE embedding IS NULL
                        ORDER BY id
                        LIMIT :batch_size
                    """),
                    {"batch_size": batch_size},
                )
                rows = result.fetchall()

            if not rows:
                break

            texts = []
            ids = []
            for row in rows:
                embed_text = f"{row[1]} {row[2]}"
                texts.append(embed_text)
                ids.append(row[0])

            try:
                embeddings = embed_texts(client, texts)
            except Exception as e:
                logger.error(f"Embedding 生成失败 (batch at id={ids[0]}): {e}")
                break

            with engine.begin() as conn:
                conn.execute(
                    text("""
                        UPDATE recipes SET embedding = data.emb::vector
                        FROM (
                            SELECT unnest(CAST(:ids AS int[])) AS id,
                                   unnest(CAST(:embeddings AS vector[])) AS emb
                        ) AS data
                        WHERE recipes.id = data.id
                    """),
                    {
                        "ids": ids,
                        "embeddings": [str(e) for e in embeddings],
                    },
                )

            processed += len(rows)
            if processed % (batch_size * 5) < batch_size or processed <= batch_size:
                logger.info(f"已处理: {processed}/{pending_count} ({processed * 100 // pending_count}%)")

    logger.info(f"Embedding 生成完成。共处理: {processed}")
    return processed


def main() -> None:
    parser = argparse.ArgumentParser(description="增量生成食谱 embedding (Ollama bge-m3)")
    parser.add_argument("--batch-size", type=int, default=64, help="每批处理数量")
    args = parser.parse_args()

    generate_embeddings(args.batch_size)


if __name__ == "__main__":
    main()
