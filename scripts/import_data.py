"""RecipeNLG 数据导入脚本 — CSV → PostgreSQL。

RecipeNLG 字段: title, ingredients (列表), directions (列表), link, source, NER
数据集: https://huggingface.co/datasets/mbien/recipe_nlg (~230万条)

用法:
    # 从 CSV 文件导入
    uv run python scripts/import_data.py --csv /path/to/RecipeNLG_dataset.csv --limit 100000

    # 从 HuggingFace 直接加载
    uv run python scripts/import_data.py --huggingface --limit 100000
"""

import argparse
import ast
import csv
import json
import sys
from pathlib import Path

from loguru import logger
from sqlalchemy import text

from open_recipe.config import settings
from open_recipe.db import engine
from open_recipe.models import Base


def import_from_csv(csv_path: Path, limit: int | None = None, batch_size: int = 1000) -> int:
    """从 RecipeNLG CSV 文件批量导入食谱到 PostgreSQL。"""
    if not csv_path.exists():
        logger.error(f"找不到 CSV 文件: {csv_path}")
        sys.exit(1)

    # 初始化数据库
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)

    logger.info(f"读取 RecipeNLG 数据: {csv_path}")

    imported = 0
    skipped = 0
    batch = []

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            if limit and (imported + skipped) >= limit + skipped and imported >= limit:
                break

            parsed = _parse_csv_row(row)
            if parsed is None:
                skipped += 1
                continue

            batch.append(parsed)

            if len(batch) >= batch_size:
                _insert_batch(batch)
                imported += len(batch)
                if imported % 10000 == 0:
                    logger.info(f"已导入: {imported}, 跳过: {skipped}")
                batch = []

            if limit and imported + len(batch) >= limit:
                break

    if batch:
        _insert_batch(batch)
        imported += len(batch)

    logger.info(f"导入完成。成功: {imported}, 跳过: {skipped}")
    return imported


def import_from_huggingface(limit: int | None = None, batch_size: int = 1000) -> int:
    """从 HuggingFace datasets 直接加载 RecipeNLG。"""
    try:
        from datasets import load_dataset
    except ImportError:
        logger.error("需要安装 datasets: uv add datasets")
        sys.exit(1)

    logger.info("从 HuggingFace 加载 RecipeNLG 数据集...")
    ds = load_dataset("mbien/recipe_nlg", split="train", trust_remote_code=True)

    if limit:
        ds = ds.select(range(min(limit, len(ds))))
        logger.info(f"限制导入数量: {limit}")

    # 初始化数据库
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)

    imported = 0
    skipped = 0
    batch = []

    for row in ds:
        title = (row.get("title") or "").strip()
        ingredients = row.get("ingredients", [])
        directions = row.get("directions", [])

        if not title or not ingredients:
            skipped += 1
            continue

        if isinstance(ingredients, str):
            ingredients = _safe_parse_list(ingredients)
        if isinstance(directions, str):
            directions = _safe_parse_list(directions)

        instructions = "\n".join(str(s) for s in directions).strip() if directions else None

        batch.append({
            "title": title,
            "ingredients": [str(i) for i in ingredients if str(i).strip()],
            "instructions": instructions,
            "cuisine": None,
            "prep_time": None,
            "source_url": row.get("link") or None,
        })

        if len(batch) >= batch_size:
            _insert_batch(batch)
            imported += len(batch)
            if imported % 10000 == 0:
                logger.info(f"已导入: {imported}, 跳过: {skipped}")
            batch = []

    if batch:
        _insert_batch(batch)
        imported += len(batch)

    logger.info(f"导入完成。成功: {imported}, 跳过: {skipped}")
    return imported


def _parse_csv_row(row: dict) -> dict | None:
    """解析 RecipeNLG CSV 行。"""
    title = (row.get("title") or "").strip()
    if not title:
        return None

    ingredients = _safe_parse_list(row.get("ingredients", "[]"))
    if not ingredients:
        return None

    directions = _safe_parse_list(row.get("directions", "[]"))
    instructions = "\n".join(str(s) for s in directions).strip() if directions else None

    ner = _safe_parse_list(row.get("NER", "[]"))

    return {
        "title": title,
        "ingredients": [str(i) for i in ingredients if str(i).strip()],
        "instructions": instructions,
        "cuisine": None,
        "prep_time": None,
        "source_url": row.get("link") or None,
        "ner": [str(n) for n in ner if str(n).strip()] or None,
    }


def _safe_parse_list(value: str) -> list:
    """安全解析 Python list 字符串，如 '["a", "b"]'。"""
    if not value or not value.strip():
        return []
    try:
        result = ast.literal_eval(value)
        return result if isinstance(result, list) else []
    except (ValueError, SyntaxError):
        try:
            result = json.loads(value)
            return result if isinstance(result, list) else []
        except (json.JSONDecodeError, TypeError):
            return []


def _insert_batch(batch: list[dict]) -> None:
    """批量插入食谱记录。"""
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO recipes (title, ingredients, instructions, cuisine, prep_time, source_url, ner)
                VALUES (:title, CAST(:ingredients AS jsonb), :instructions, :cuisine, :prep_time, :source_url, CAST(:ner AS jsonb))
                ON CONFLICT DO NOTHING
            """),
            [
                {
                    **row,
                    "ingredients": json.dumps(row["ingredients"]),
                    "ner": json.dumps(row["ner"]) if row.get("ner") else None,
                }
                for row in batch
            ],
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="导入 RecipeNLG 数据到 PostgreSQL")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv", type=Path, help="RecipeNLG CSV 文件路径")
    group.add_argument("--huggingface", action="store_true", help="从 HuggingFace 直接加载")
    parser.add_argument("--limit", type=int, default=None, help="最大导入数量")
    parser.add_argument("--batch-size", type=int, default=1000, help="批量插入大小")
    args = parser.parse_args()

    if args.huggingface:
        import_from_huggingface(args.limit, args.batch_size)
    else:
        import_from_csv(args.csv, args.limit, args.batch_size)


if __name__ == "__main__":
    main()
